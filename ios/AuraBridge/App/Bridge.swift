// The app's only decision-maker: turns hub commands into glasses actions and reports state back.

import Foundation
import MWDATCamera
import MWDATCore
import Observation
import UIKit

@Observable
@MainActor
final class Bridge {
  let glasses: Glasses
  private(set) var hubConnected = false
  private(set) var hubURL: String
  private(set) var name: String
  private(set) var lastError: String?

  @ObservationIgnored private let hub = HubClient()
  @ObservationIgnored private let microphone = Microphone()
  @ObservationIgnored private let sensors: Sensors
  @ObservationIgnored private var photo: PhotoRequest?
  @ObservationIgnored private var streamOwner: StreamOwner?  // nil: nobody wants the camera on
  @ObservationIgnored private var startWhenReady = false  // start or restart once the session allows
  @ObservationIgnored private var statusLoop: Task<Void, Never>?

  /// A photo-owned stream is stopped after the photo; a user-owned one never is.
  private enum StreamOwner { case user, photo }

  private struct PhotoRequest {
    let requestedAt: ContinuousClock.Instant
    let oneShot: Bool  // the camera was off when requested
    let settle: Duration
    var captureIssued = false
  }

  private static let nameKey = "testbedName"
  private static let idKey = "phoneId"

  init(glasses: Glasses) {
    self.glasses = glasses
    self.sensors = Sensors(hub: hub)
    self.hubURL = hub.url
    self.name = UserDefaults.standard.string(forKey: Self.nameKey) ?? "My testbed"

    let phoneId = UserDefaults.standard.string(forKey: Self.idKey) ?? UUID().uuidString
    UserDefaults.standard.set(phoneId, forKey: Self.idKey)
    UIDevice.current.isBatteryMonitoringEnabled = true

    let hub = self.hub
    glasses.onFrame = { sample in
      guard let unit = HEVCPacketizer.accessUnit(from: sample) else { return }
      hub.sendVideo(unit.data, keyframe: unit.keyframe)
    }
    glasses.onPhoto = { [weak self] jpeg in self?.photoArrived(jpeg) }
    glasses.onChange = { [weak self] in self?.glassesChanged() }
    glasses.onError = { [weak self] message in self?.report(message) }
    microphone.onStop = { [weak self] reason in
      self?.report("Microphone stopped: \(reason)")
      self?.sendStatus()
    }

    configureHub()
    hub.connect()
    statusLoop = Task { [weak self] in
      while !Task.isCancelled {
        self?.sendStatus()
        try? await Task.sleep(for: .seconds(2))
      }
    }
  }

  func update(hubURL: String, name: String) {
    let trimmedName = name.trimmingCharacters(in: .whitespacesAndNewlines)
    self.name = trimmedName.isEmpty ? self.name : trimmedName
    UserDefaults.standard.set(self.name, forKey: Self.nameKey)
    configureHub()
    hub.setURL(hubURL)
    self.hubURL = hub.url
  }

  private func configureHub() {
    hub.configure(
      phoneId: UserDefaults.standard.string(forKey: Self.idKey) ?? "unknown", name: name,
      onCommand: { [weak self] text in Task { @MainActor in self?.handle(text) } },
      onConnection: { [weak self] connected in
        Task { @MainActor in
          self?.hubConnected = connected
          if connected { self?.sendStatus() }
        }
      })
  }

  // MARK: Commands

  private func handle(_ text: String) {
    guard let command = HubCommand(json: text) else { return }
    switch command.name {
    case "status": break
    case "start_session": glasses.startSession()
    case "stop_session":
      stopStream()
      microphone.stop()
      glasses.stopSession()
    case "start_stream":
      configure(command)
      requestStream(for: .user)
    case "stop_stream":
      stopStream()
    case "set_stream":
      configure(command)
      if glasses.streamActive {
        startWhenReady = true  // glassesChanged restarts it with the new settings once stopped
        glasses.stopStream()
      }
    case "photo": takePhoto(settleMs: command.int("settle_ms") ?? 600)
    case "mic_start": startMicrophone()
    case "mic_stop": microphone.stop()
    case "motion_start":
      guard let session = startedSession() else { return }
      sensors.startMotion(session: session, hz: command.int("hz") ?? 15)
    case "motion_stop": sensors.stopMotion()
    case "inputs_start":
      guard let session = startedSession() else { return }
      sensors.startInputs(session: session)
    case "inputs_stop": sensors.stopInputs(session: glasses.session)
    default: report("Unknown command: \(command.name)")
    }
    sendStatus()
  }

  private func configure(_ command: HubCommand) {
    glasses.setResolution(command.string("resolution"))
    if let fps = command.int("fps"), [2, 7, 15, 24, 30].contains(fps) { glasses.frameRate = UInt(fps) }
  }

  private func startedSession() -> DeviceSession? {
    guard glasses.isSessionStarted, let session = glasses.session else {
      report("Connect the glasses first (start a session).")
      return nil
    }
    return session
  }

  private func requestStream(for owner: StreamOwner) {
    if streamOwner != .user { streamOwner = owner }
    startWhenReady = true
    if !glasses.hasSession { glasses.startSession() }
    glassesChanged()
  }

  private func stopStream() {
    streamOwner = nil
    startWhenReady = false
    glasses.stopStream()
  }

  private func glassesChanged() {
    if !glasses.hasSession {
      streamOwner = nil  // a new session starts with the camera off
      startWhenReady = false
      sensors.reset()
      failPhoto("session ended")
    } else if !glasses.streamActive {
      if startWhenReady, streamOwner != nil {
        if glasses.isSessionStarted {
          startWhenReady = false
          Task { await glasses.startStream { [weak self] in self?.streamOwner != nil } }
        }
      } else {
        // Stopped by the user, the glasses, an error, or a finished photo.
        streamOwner = nil
        failPhoto("the stream stopped before the photo arrived")
      }
    } else if photo?.captureIssued == false, glasses.isStreaming {
      scheduleCapture()
    }
    sendStatus()
  }

  // MARK: Photos

  private func takePhoto(settleMs: Int) {
    guard photo == nil else { return report("A photo is already in progress.") }
    let oneShot = !glasses.streamActive
    let requestedAt = ContinuousClock.now
    photo = PhotoRequest(requestedAt: requestedAt, oneShot: oneShot, settle: .milliseconds(oneShot ? max(settleMs, 0) : 0))
    hub.sendJSON(["type": "photo_started", "one_shot": oneShot])
    if oneShot {
      requestStream(for: .photo)  // glassesChanged captures once frames flow
    } else if glasses.isStreaming {
      scheduleCapture()
    }
    Task { [weak self] in
      try? await Task.sleep(for: .seconds(20))
      guard let self, self.photo?.requestedAt == requestedAt else { return }
      self.failPhoto("timed out after 20 s")
    }
  }

  /// Waits for the exposure to settle (one-shot only), then captures.
  private func scheduleCapture() {
    guard var request = photo, !request.captureIssued else { return }
    request.captureIssued = true
    photo = request
    Task { [weak self] in
      if request.settle > .zero { try? await Task.sleep(for: request.settle) }
      guard let self, self.photo != nil else { return }
      if !self.glasses.capturePhoto() { self.failPhoto("the glasses refused the capture") }
    }
  }

  private func photoArrived(_ jpeg: Data) {
    let request = photo
    photo = nil
    var meta: [String: Any] = ["type": "photo", "bytes": jpeg.count, "one_shot": request?.oneShot ?? false]
    if let request {
      let elapsed = request.requestedAt.duration(to: .now).components
      meta["elapsed_ms"] = Int(elapsed.seconds) * 1000 + Int(elapsed.attoseconds / 1_000_000_000_000_000)
    }
    if let image = UIImage(data: jpeg) {
      meta["width"] = Int(image.size.width * image.scale)
      meta["height"] = Int(image.size.height * image.scale)
    }
    hub.sendJSON(meta)
    hub.sendPhoto(jpeg)
    if streamOwner == .photo { stopStream() }
  }

  private func failPhoto(_ reason: String) {
    guard photo != nil else { return }
    photo = nil
    hub.sendJSON(["type": "photo_error", "message": reason])
    if streamOwner == .photo { stopStream() }
  }

  // MARK: Microphone

  private func startMicrophone() {
    let hub = self.hub
    do {
      try microphone.start { samples, rate in hub.sendAudio(samples, sampleRate: rate) }
    } catch {
      microphone.stop()
      report(error.localizedDescription)
    }
    sendStatus()
  }

  // MARK: Status

  private func report(_ message: String) {
    lastError = message
    hub.sendJSON(["type": "error", "message": message])
  }

  private func sendStatus() {
    guard hubConnected else { return }
    let phone = UIDevice.current
    let app: String =
      switch UIApplication.shared.applicationState {
      case .active: "foreground"
      case .background: "background"
      default: "inactive"
      }
    hub.sendJSON([
      "type": "status",
      "name": name,
      "registered": glasses.registration == .registered,
      "session": glasses.sessionText,
      "stream": glasses.streamText,
      "resolution": glasses.resolutionText,
      "fps": Int(glasses.frameRate),
      "mic": microphone.isRunning,
      "photo_pending": photo != nil,
      "video_bytes_sent": hub.videoBytesSent,
      "glasses": glasses.deviceStatus(),
      "handset": [
        "battery": phone.batteryLevel >= 0 ? Int((phone.batteryLevel * 100).rounded()) : -1,
        "charging": phone.batteryState == .charging || phone.batteryState == .full,
        "low_power": ProcessInfo.processInfo.isLowPowerModeEnabled,
        "app": app,
      ] as [String: Any],
      "sensors": sensors.statusSnapshot(),
    ])
  }
}
