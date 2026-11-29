// Owns registration, the DAT device session and the camera stream. Talks only to the SDK;
// Bridge decides what to do with frames, photos and state changes.

import CoreMedia
import MWDATCamera
import MWDATCore
import Observation

@Observable
@MainActor
final class Glasses {
  private(set) var registration: RegistrationState
  private(set) var activeDevice: DeviceIdentifier?
  private(set) var sessionState: DeviceSessionState = .idle
  private(set) var streamState: StreamState = .stopped
  var resolution: StreamingResolution = .high
  var frameRate: UInt = 24

  @ObservationIgnored var onFrame: (@Sendable (CMSampleBuffer) -> Void)?
  @ObservationIgnored var onPhoto: ((Data) -> Void)?
  @ObservationIgnored var onChange: (() -> Void)?
  @ObservationIgnored var onError: ((String) -> Void)?

  @ObservationIgnored private let wearables: WearablesInterface
  @ObservationIgnored private let selector: AutoDeviceSelector
  @ObservationIgnored private(set) var session: DeviceSession?
  @ObservationIgnored private var camera: MWDATCamera.Camera?
  @ObservationIgnored private var isStartingStream = false
  @ObservationIgnored private let sessionTokens = ListenerTokenBag()
  @ObservationIgnored private let streamTokens = ListenerTokenBag()
  @ObservationIgnored private var monitors: [Task<Void, Never>] = []

  init(wearables: WearablesInterface) {
    self.wearables = wearables
    self.selector = AutoDeviceSelector(wearables: wearables)
    self.registration = wearables.registrationState
    monitors.append(
      Task { [weak self] in
        for await state in wearables.registrationStateStream() {
          self?.registration = state
          self?.onChange?()
        }
      })
    let selector = self.selector
    monitors.append(
      Task { [weak self] in
        for await device in selector.activeDeviceStream() {
          self?.activeDevice = device
          self?.onChange?()
        }
      })
  }

  isolated deinit {
    monitors.forEach { $0.cancel() }
    session?.stop()
  }

  var isStreaming: Bool { streamState == .streaming }
  var hasStream: Bool { streamState != .stopped }
  /// A stream exists or is being set up (the permission check can take minutes).
  var streamActive: Bool { hasStream || isStartingStream }
  var isSessionStarted: Bool { sessionState == .started }
  var hasSession: Bool { session != nil }

  // MARK: Registration (one-time link with the Meta AI app)

  func register() async {
    do { try await wearables.startRegistration() } catch { onError?("\(error)") }
  }

  func unregister() async {
    do { try await wearables.startUnregistration() } catch { onError?("\(error)") }
  }

  // MARK: Session

  func startSession() {
    guard session == nil else { return }
    do throws(DeviceSessionError) {
      let newSession = try wearables.createSession(deviceSelector: selector)
      session = newSession
      let id = ObjectIdentifier(newSession)
      newSession.statePublisher.listen { [weak self] state in
        Task { @MainActor in self?.sessionChanged(state, id: id) }
      }.store(in: sessionTokens)
      newSession.errorPublisher.listen { [weak self] error in
        Task { @MainActor in self?.onError?(error.localizedDescription) }
      }.store(in: sessionTokens)
      sessionState = .starting
      try newSession.start()
    } catch {
      onError?(error.localizedDescription)
      endSession()
    }
  }

  func stopSession() {
    guard let session else { return }
    sessionState = .stopping
    session.stop()
  }

  private func sessionChanged(_ state: DeviceSessionState, id: ObjectIdentifier) {
    guard let session, ObjectIdentifier(session) == id else { return }
    sessionState = state
    if state == .stopped { endSession() }
    onChange?()
  }

  private func endSession() {
    sessionTokens.clear()
    session = nil
    sessionState = .idle
    endStream()
  }

  // MARK: Stream

  /// `isWanted` is checked again after the permission step, so a stop sent meanwhile wins.
  func startStream(isWanted: () -> Bool) async {
    guard isSessionStarted, camera == nil, !isStartingStream else { return }
    isStartingStream = true
    defer {
      isStartingStream = false
      onChange?()
    }
    do {
      if try await wearables.checkPermissionStatus(.camera) != .granted {
        // Opens the Meta AI app once; the phone must be unlocked for this.
        guard try await wearables.requestPermission(.camera) == .granted else {
          onError?("Camera permission was denied in the Meta AI app.")
          return
        }
      }
    } catch {
      onError?(error.localizedDescription)
      return
    }
    guard isWanted(), let session, isSessionStarted, camera == nil else { return }

    let config = StreamConfiguration(videoCodec: VideoCodec.hvc1, resolution: resolution, frameRate: frameRate)
    do {
      guard let newCamera = try session.addCamera(config: config) else {
        onError?("The glasses did not provide a camera.")
        return
      }
      camera = newCamera
      listen(to: newCamera.stream)
      streamState = .starting
      newCamera.stream.start()
    } catch {
      camera = nil
      onError?(error.localizedDescription)
    }
  }

  func stopStream() {
    guard let camera else { return }
    streamState = .stopping
    camera.stop()
  }

  /// Photo while streaming; the JPEG arrives later through `onPhoto`.
  func capturePhoto() -> Bool {
    camera?.stream.capturePhoto(format: .jpeg) ?? false
  }

  private func listen(to stream: MWDATCamera.Stream) {
    let forward = onFrame
    stream.videoFramePublisher.listen { frame in
      forward?(frame.sampleBuffer)
    }.store(in: streamTokens)
    stream.statePublisher.listen { [weak self] state in
      Task { @MainActor in self?.streamChanged(state) }
    }.store(in: streamTokens)
    stream.errorPublisher.listen { [weak self] error in
      Task { @MainActor in self?.onError?(error.localizedDescription) }
    }.store(in: streamTokens)
    stream.photoDataPublisher.listen { [weak self] photo in
      let jpeg = photo.data
      Task { @MainActor in self?.onPhoto?(jpeg) }
    }.store(in: streamTokens)
  }

  private func streamChanged(_ state: StreamState) {
    streamState = state
    if state == .stopped { endStream() }
    onChange?()
  }

  private func endStream() {
    streamTokens.clear()
    camera?.stop()  // detaches the camera so the next start can add a new one
    camera = nil
    streamState = .stopped
  }

  // MARK: Readouts

  var sessionText: String { sessionState.description }

  var streamText: String {
    switch streamState {
    case .streaming: "streaming"
    case .starting: "starting"
    case .waitingForDevice: "waiting for device"
    case .stopping: "stopping"
    case .stopped: "stopped"
    case .paused: "paused"
    }
  }

  var resolutionText: String {
    if resolution == .low { return "low" }
    if resolution == .medium { return "medium" }
    return "high"
  }

  func setResolution(_ name: String?) {
    switch name {
    case "low": resolution = .low
    case "medium": resolution = .medium
    case "high": resolution = .high
    default: break
    }
  }

  /// The SDK's device properties are not observable; Bridge polls this every 2 s.
  func info() -> GlassesInfo {
    guard let id = activeDevice, let device = wearables.deviceForIdentifier(id) else { return GlassesInfo() }
    return GlassesInfo(
      available: true,
      name: device.name.isEmpty ? "Meta glasses" : device.name,
      link: String(describing: device.linkState),
      battery: device.batteryLevel.flatMap { $0 > 0 ? Int($0) : nil },
      charging: String(describing: device.chargingState),
      thermal: String(describing: device.thermalLevel),
      worn: String(describing: device.donState))
  }
}

struct GlassesInfo: Equatable {
  var available = false
  var name: String?
  var link: String?
  var battery: Int?
  var charging: String?
  var thermal: String?
  var worn: String?

  var status: [String: Any] {
    var status: [String: Any] = ["available": available]
    let fields: [(String, Any?)] = [
      ("name", name), ("link", link), ("battery", battery), ("charging", charging), ("thermal", thermal), ("worn", worn),
    ]
    for (key, value) in fields { if let value { status[key] = value } }
    return status
  }
}
