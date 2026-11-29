// Experimental DAT capabilities: Motion (IMU) and Inputs (glasses buttons).
// Compiles without the MWDATMotion/MWDATInputs products and then reports "not_linked".
// Every attach result goes to the hub as a "capability" event.

import Foundation
import MWDATCore

#if canImport(MWDATMotion)
import MWDATMotion
#endif
#if canImport(MWDATInputs)
import MWDATInputs
#endif

@MainActor
final class Sensors {
  #if canImport(MWDATMotion)
  static let motionLinked = true
  private var motion: Motion?
  private var motionTask: Task<Void, Never>?
  private let motionTokens = ListenerTokenBag()
  private var wantMotion = false
  private var lastMotionSentAt: TimeInterval = 0
  private var motionSendInterval: TimeInterval = 1.0 / 15
  #else
  static let motionLinked = false
  #endif

  #if canImport(MWDATInputs)
  static let inputsLinked = true
  private var inputs: Inputs?
  private var inputsEndedAttached = false  // SDK: a terminal error ends events but keeps the capability attached
  private var inputsTask: Task<Void, Never>?
  private let inputsTokens = ListenerTokenBag()
  #else
  static let inputsLinked = false
  #endif

  private(set) var motionStatus = "off"
  private(set) var inputsStatus = "off"
  /// Samples received from the SDK since Motion attached (before throttling). 0 while "started" = no data.
  private var motionSamples = 0
  private let hub: HubClient

  init(hub: HubClient) {
    self.hub = hub
  }

  func statusSnapshot() -> [String: Any] {
    [
      "motion_linked": Self.motionLinked,
      "inputs_linked": Self.inputsLinked,
      "motion": motionStatus,
      "inputs": inputsStatus,
      "motion_samples": motionSamples,
    ]
  }

  /// Session ended: everything attached to it is gone.
  func reset() {
    #if canImport(MWDATMotion)
    motionTask?.cancel()
    motionTask = nil
    motion = nil
    wantMotion = false
    motionTokens.clear()
    #endif
    #if canImport(MWDATInputs)
    inputsTask?.cancel()
    inputsTask = nil
    inputs = nil
    inputsEndedAttached = false
    inputsTokens.clear()
    #endif
    motionStatus = "off"
    inputsStatus = "off"
  }

  /// Requested; attaches once the session has started.
  func waiting(_ capability: String) {
    guard (capability == "motion" ? motionStatus : inputsStatus) != "waiting" else { return }
    report(capability, "waiting", "connecting to the glasses")
  }

  private func report(_ capability: String, _ result: String, _ detail: String = "") {
    if capability == "motion" { motionStatus = result } else { inputsStatus = result }
    hub.sendJSON(["type": "capability", "name": capability, "result": result, "detail": detail])
  }

  // MARK: - Motion

  func startMotion(session: DeviceSession, hz: Int) {
    #if canImport(MWDATMotion)
    wantMotion = true
    if let motion {
      motion.start()
      report("motion", "started", "restarted existing capability")
      return
    }
    let attached: Motion?
    do {
      attached = try session.addMotion(
        configuration: MotionConfiguration(
          samplingRate: hz >= 60 ? .hz60 : hz >= 30 ? .hz30 : hz >= 24 ? .hz24 : hz >= 15 ? .hz15 : hz >= 10 ? .hz10 : .hz5
        )
      )
    } catch {
      report("motion", "error", "\(error)")
      return
    }
    guard let attached else {
      report("motion", "unavailable", "the glasses report no motion sensors")
      return
    }
    motion = attached
    motionSamples = 0
    motionSendInterval = 1.0 / Double(min(max(hz, 5), 30))

    let samples = attached.samples
    motionTask = Task { [weak self] in
      for await sample in samples {
        self?.forward(sample)
      }
    }
    attached.statePublisher.listen { [weak self] state in
      let stopped: Bool
      if case .stopped = state { stopped = true } else { stopped = false }
      let text = String(describing: state)
      Task { @MainActor in self?.motionStateChanged(text, stopped: stopped) }
    }.store(in: motionTokens)
    attached.errorPublisher.listen { [weak self] error in
      Task { @MainActor in self?.report("motion", "error", "\(error)") }
    }.store(in: motionTokens)
    attached.start()
    report("motion", "attached", "\(hz) Hz requested")
    #else
    report("motion", "not_linked", "add the MWDATMotion package product to the app target")
    #endif
  }

  func stopMotion() {
    #if canImport(MWDATMotion)
    wantMotion = false
    motion?.stop()
    #endif
    report("motion", "off")
  }

  #if canImport(MWDATMotion)
  private func motionStateChanged(_ description: String, stopped: Bool) {
    // A photo capture stops Motion (Meta BirdSpotter sample); restart it if still wanted.
    if stopped, wantMotion {
      motion?.start()
      report("motion", "restarting", "stopped unexpectedly (\(description))")
    } else {
      report("motion", description)
    }
  }

  private func forward(_ sample: MotionSample) {
    motionSamples += 1
    if motionSamples == 1 {
      let fields = [
        sample.orientation != nil ? "orientation" : nil, sample.accelerometer != nil ? "accel" : nil,
        sample.gyroscope != nil ? "gyro" : nil, sample.magnetometer != nil ? "mag" : nil,
      ].compactMap { $0 }
      report("motion", "receiving", "first sample from \(sample.source) has: \(fields.joined(separator: ", "))")
    }
    let now = ProcessInfo.processInfo.systemUptime
    // 0.8: samples at exactly the requested rate jitter; a strict limit would drop every other one,
    // and the hub integrates the gyroscope over the gaps.
    guard now - lastMotionSentAt >= motionSendInterval * 0.8 else { return }
    lastMotionSentAt = now
    var message: [String: Any] = [
      "type": "motion",
      "source": String(describing: sample.source),
      "t_ms": Double(sample.timestampNs) / 1_000_000,
    ]
    if let q = sample.orientation {
      message["q"] = [Double(q.x), Double(q.y), Double(q.z), Double(q.w)]
    }
    if let a = sample.accelerometer {
      message["accel"] = [Double(a.x), Double(a.y), Double(a.z)]
    }
    if let g = sample.gyroscope {
      message["gyro"] = [Double(g.x), Double(g.y), Double(g.z)]
    }
    if let m = sample.magnetometer {
      message["mag"] = [Double(m.x), Double(m.y), Double(m.z)]
    }
    hub.sendJSON(message)
  }
  #endif

  // MARK: - Inputs

  func startInputs(session: DeviceSession) {
    #if canImport(MWDATInputs)
    if inputs != nil {
      report("inputs", "attached", "already attached")
      return
    }
    if inputsEndedAttached {
      _ = try? session.removeInputs()
      inputsEndedAttached = false
    }
    let attached: Inputs?
    do {
      // Every known source; "back" stays with the system.
      attached = try session.addInputs(configuration: InputsConfiguration(consumeBack: false))
    } catch {
      report("inputs", "error", "\(error)")
      return
    }
    guard let attached else {
      report("inputs", "unavailable", "the glasses report no inputs (or the session is not started)")
      return
    }
    inputs = attached
    let events = attached.events
    inputsTask = Task { [weak self] in
      for await event in events {
        self?.forward(event)
      }
      guard !Task.isCancelled else { return }
      self?.inputsEnded()
    }
    attached.statePublisher.listen { [weak self] state in
      Task { @MainActor in self?.report("inputs", String(describing: state)) }
    }.store(in: inputsTokens)
    attached.errorPublisher.listen { [weak self] error in
      Task { @MainActor in self?.report("inputs", "error", "\(error)") }
    }.store(in: inputsTokens)
    report("inputs", "attached")
    #else
    report("inputs", "not_linked", "add the MWDATInputs package product to the app target")
    #endif
  }

  func stopInputs(session: DeviceSession?) {
    #if canImport(MWDATInputs)
    inputsTask?.cancel()
    inputsTask = nil
    inputsTokens.clear()
    if inputs != nil, let session { _ = try? session.removeInputs() }
    inputs = nil
    #endif
    report("inputs", "off")
  }

  #if canImport(MWDATInputs)
  private func inputsEnded() {
    inputsTask = nil
    inputsTokens.clear()
    inputs = nil
    inputsEndedAttached = true
    report("inputs", "ended", "event stream ended; Enable buttons re-attaches")
  }

  /// `gesture` names the input for hub bindings, e.g. "capture:shortPress", "nav:up", "select".
  private func forward(_ event: InputEvent) {
    var message: [String: Any] = ["type": "input", "event": String(describing: event)]
    switch event {
    case .nav(let direction, let source, _):
      message["gesture"] = "nav:\(direction)"
      message["source"] = String(describing: source)
    case .select:
      message["gesture"] = "select"
    case .back:
      message["gesture"] = "back"
    case .button(let button, let source, _):
      message["gesture"] = "button:\(button)"
      message["source"] = String(describing: source)
    case .capture(let pressType, let source, _):
      message["gesture"] = "capture:\(pressType)"
      message["source"] = String(describing: source)
    case .drag(let action, let x, let y, let dx, let dy, _, _):
      message["gesture"] = "drag:\(action)"
      message["drag"] = [Double(x), Double(y), Double(dx), Double(dy)]
    @unknown default:
      message["gesture"] = "other"
    }
    if message["source"] == nil, let source = Self.source(in: message["event"] as? String) { message["source"] = source }
    hub.sendJSON(message)
  }

  /// The source of cases whose payload this file does not unpack, read from the event's description.
  private static func source(in description: String?) -> String? {
    guard let description else { return nil }
    return ["captouch", "captureButton", "actionButton"].first { description.contains($0) }
  }
  #endif
}
