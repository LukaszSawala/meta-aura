// The phone's single WebSocket to the hub. Thread-safe: called from SDK callbacks,
// the audio thread and the main actor. Reconnects every 2 s until it succeeds.

import Foundation
import os

final class HubClient: Sendable {
  /// Video units allowed in flight before we drop until the next keyframe (~0.5 s at 24 fps).
  private static let maxVideoInFlight = 12
  private static let urlKey = "hubURL"
  static let defaultURL = "ws://192.168.178.100:8765/phone"

  private struct State {
    var url: String
    var hello: String = ""
    var task: URLSessionWebSocketTask?
    var generation = 0
    var connected = false
    var reconnectPending = false
    var videoInFlight = 0
    var waitingForKeyframe = true
    var videoBytesSent = 0
    var onCommand: (@Sendable (String) -> Void)?
    var onConnection: (@Sendable (Bool) -> Void)?
  }

  private let session: URLSession
  private let state: OSAllocatedUnfairLock<State>
  private let log = Logger(subsystem: "aura", category: "hub")

  init() {
    session = URLSession(configuration: .default)
    let url = UserDefaults.standard.string(forKey: Self.urlKey) ?? Self.defaultURL
    state = OSAllocatedUnfairLock(uncheckedState: State(url: url))
  }

  var url: String { state.withLock { $0.url } }
  var isConnected: Bool { state.withLock { $0.connected } }
  var videoBytesSent: Int { state.withLock { $0.videoBytesSent } }

  func configure(
    phoneId: String, name: String,
    onCommand: @escaping @Sendable (String) -> Void,
    onConnection: @escaping @Sendable (Bool) -> Void
  ) {
    let hello: [String: Any] = ["type": "hello", "protocol": HubProtocol.version, "phone_id": phoneId, "name": name]
    let text = (try? JSONSerialization.data(withJSONObject: hello)).flatMap { String(data: $0, encoding: .utf8) } ?? ""
    state.withLock { s in
      s.hello = text
      s.onCommand = onCommand
      s.onConnection = onConnection
    }
  }

  func setURL(_ url: String) {
    let trimmed = url.trimmingCharacters(in: .whitespacesAndNewlines)
    UserDefaults.standard.set(trimmed, forKey: Self.urlKey)
    state.withLock { $0.url = trimmed }
    reconnect()
  }

  func reconnect() {
    drop(retry: false)
    connect()
  }

  // MARK: Sending

  func sendJSON(_ object: [String: Any]) {
    guard let data = try? JSONSerialization.data(withJSONObject: object),
      let text = String(data: data, encoding: .utf8),
      let socket = currentSocket()
    else { return }
    socket.task.send(.string(text)) { [weak self] error in
      if let error { self?.fail(error, generation: socket.generation) }
    }
  }

  /// Completions carry the generation they were sent on, so a dead socket cannot touch the live one.
  private struct Socket: Sendable {
    let task: URLSessionWebSocketTask
    let generation: Int
  }

  private func currentSocket() -> Socket? {
    state.withLock { s in
      guard s.connected, let task = s.task else { return nil }
      return Socket(task: task, generation: s.generation)
    }
  }

  /// HEVC units must arrive in order, so under backpressure we skip to the next keyframe.
  func sendVideo(_ accessUnit: Data, keyframe: Bool) {
    let sending: Socket? = state.withLock { s in
      guard s.connected, let task = s.task else { return nil }
      if s.videoInFlight >= Self.maxVideoInFlight { s.waitingForKeyframe = true }
      if s.waitingForKeyframe {
        guard keyframe, s.videoInFlight < Self.maxVideoInFlight else { return nil }
        s.waitingForKeyframe = false
      }
      s.videoInFlight += 1
      s.videoBytesSent += accessUnit.count
      return Socket(task: task, generation: s.generation)
    }
    guard let socket = sending else { return }
    let packet = HubProtocol.packet(.video, HubProtocol.videoPayload(accessUnit, keyframe: keyframe))
    socket.task.send(.data(packet)) { [weak self] error in
      self?.state.withLock { s in
        if s.generation == socket.generation { s.videoInFlight -= 1 }
      }
      if let error { self?.fail(error, generation: socket.generation) }
    }
  }

  func sendPhoto(_ jpeg: Data) { sendBinary(HubProtocol.packet(.photo, jpeg)) }

  func sendAudio(_ samples: [Float], sampleRate: Double) {
    sendBinary(HubProtocol.packet(.audio, HubProtocol.audioPayload(samples, sampleRate: sampleRate)))
  }

  private func sendBinary(_ packet: Data) {
    guard let socket = currentSocket() else { return }
    socket.task.send(.data(packet)) { [weak self] error in
      if let error { self?.fail(error, generation: socket.generation) }
    }
  }

  // MARK: Connection

  func connect() {
    let started: (URLSessionWebSocketTask, Int, String)? = state.withLock { s in
      s.reconnectPending = false
      guard s.task == nil, let url = URL(string: s.url), url.scheme == "ws" || url.scheme == "wss" else { return nil }
      let task = session.webSocketTask(with: url)
      task.maximumMessageSize = 16 * 1024 * 1024
      s.generation += 1
      s.task = task
      return (task, s.generation, s.hello)
    }
    guard let started else { return }
    let (task, generation, hello) = started
    task.resume()
    task.send(.string(hello)) { [weak self] error in
      guard let self else { return }
      if let error { return self.fail(error, generation: generation) }
      let changed = self.state.withLock { s -> Bool in
        guard s.generation == generation, !s.connected else { return false }
        s.connected = true
        s.waitingForKeyframe = true
        return true
      }
      if changed { self.notify(true) }
      self.receive(task, generation: generation)
    }
  }

  private func receive(_ task: URLSessionWebSocketTask, generation: Int) {
    task.receive { [weak self] result in
      guard let self else { return }
      switch result {
      case .failure(let error):
        self.fail(error, generation: generation)
      case .success(.string(let text)):
        // Answered here, off the main actor, so the hub's clock estimate is not delayed by UI work.
        if let command = HubCommand(json: text), command.name == "ping" {
          let phoneMs = Int(Date().timeIntervalSince1970 * 1000)
          self.sendJSON(["type": "pong", "hub_ms": command.int("hub_ms") ?? 0, "phone_ms": phoneMs])
        } else {
          self.state.withLock { $0.onCommand }?(text)
        }
        self.receive(task, generation: generation)
      case .success:
        self.receive(task, generation: generation)
      }
    }
  }

  private func fail(_ error: Error, generation: Int) {
    guard generation == state.withLock({ $0.generation }) else { return }
    log.error("hub connection: \(error.localizedDescription, privacy: .public)")
    drop(retry: true)
  }

  private func drop(retry: Bool) {
    let (task, wasConnected, scheduleRetry) = state.withLock { s -> (URLSessionWebSocketTask?, Bool, Bool) in
      let result = (s.task, s.connected, retry && !s.reconnectPending)
      s.task = nil
      s.connected = false
      s.videoInFlight = 0
      s.generation += 1
      if result.2 { s.reconnectPending = true }
      return result
    }
    task?.cancel(with: .goingAway, reason: nil)
    if wasConnected { notify(false) }
    if scheduleRetry {
      DispatchQueue.global().asyncAfter(deadline: .now() + 2) { [weak self] in self?.connect() }
    }
  }

  private func notify(_ connected: Bool) {
    state.withLock { $0.onConnection }?(connected)
  }
}
