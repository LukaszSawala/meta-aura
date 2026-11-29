// Glasses microphone over Bluetooth HFP. Never falls back to the phone's own mic.

import AVFoundation

enum MicrophoneError: LocalizedError {
  case permissionDenied
  case permissionNeedsForeground
  case glassesMicUnavailable
  case audioSession(String)

  var errorDescription: String? {
    switch self {
    case .permissionDenied: "Microphone permission is off (iPhone Settings > AuraBridge)."
    case .permissionNeedsForeground: "Open AuraBridge on the phone once to answer the microphone prompt."
    case .glassesMicUnavailable: "The glasses microphone (Bluetooth HFP) is not available."
    case .audioSession(let reason): "iOS refused the audio session: \(reason)"
    }
  }
}

@MainActor
final class Microphone {
  private let engine = AVAudioEngine()
  private var observers: [NSObjectProtocol] = []
  private(set) var isRunning = false
  /// iOS stopped the engine (route change or interruption); the argument says which.
  var onStop: ((String) -> Void)?

  /// Call while the app is in the foreground (the prompt cannot appear in the background).
  static func requestPermission() async {
    if AVAudioApplication.shared.recordPermission == .undetermined {
      _ = await AVAudioApplication.requestRecordPermission()
    }
  }

  func start(onSamples: @escaping @Sendable ([Float], Double) -> Void) throws {
    guard !isRunning else { return }
    switch AVAudioApplication.shared.recordPermission {
    case .granted: break
    case .undetermined: throw MicrophoneError.permissionNeedsForeground
    default: throw MicrophoneError.permissionDenied
    }

    let audio = AVAudioSession.sharedInstance()
    do {
      try audio.setCategory(.playAndRecord, mode: .videoRecording, options: [.allowBluetoothHFP, .mixWithOthers])
      try audio.setActive(true)
    } catch {
      // Code 561145187 ('!rec') means iOS will not start recording while the app is in the background.
      throw MicrophoneError.audioSession(Self.describe(error))
    }
    guard let glasses = audio.availableInputs?.first(where: { $0.portType == .bluetoothHFP }) else {
      throw MicrophoneError.glassesMicUnavailable
    }
    try audio.setPreferredInput(glasses)
    let input = engine.inputNode
    let format = input.inputFormat(forBus: 0)
    guard audio.currentRoute.inputs.contains(where: { $0.portType == .bluetoothHFP }), format.sampleRate > 0 else {
      throw MicrophoneError.glassesMicUnavailable
    }
    Self.installTap(on: input, format: format, onSamples: onSamples)
    do {
      try engine.start()
    } catch {
      input.removeTap(onBus: 0)
      throw MicrophoneError.audioSession(Self.describe(error))
    }
    isRunning = true
    watchForStops()
  }

  /// iOS stops the engine on a route or sample-rate change and on interruptions, without an error.
  private func watchForStops() {
    let center = NotificationCenter.default
    observers = [
      center.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { [weak self] _ in
        MainActor.assumeIsolated { self?.stopped(because: "the audio route changed") }
      },
      center.addObserver(forName: AVAudioSession.interruptionNotification, object: nil, queue: .main) {
        [weak self] note in
        let type = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt
        guard type == AVAudioSession.InterruptionType.began.rawValue else { return }
        MainActor.assumeIsolated { self?.stopped(because: "iOS interrupted audio (call, Siri or another app)") }
      },
    ]
  }

  private func stopped(because reason: String) {
    guard isRunning else { return }
    stop()
    onStop?(reason)
  }

  func stop() {
    guard isRunning else { return }
    observers.forEach { NotificationCenter.default.removeObserver($0) }
    observers = []
    engine.stop()
    engine.inputNode.removeTap(onBus: 0)
    try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    isRunning = false
  }

  private static func describe(_ error: Error) -> String {
    let ns = error as NSError
    return "\(ns.localizedDescription) (code \(ns.code))"
  }

  /// Nonisolated so the tap closure is not main-actor isolated: it runs on the audio thread.
  nonisolated private static func installTap(
    on node: AVAudioInputNode, format: AVAudioFormat, onSamples: @escaping @Sendable ([Float], Double) -> Void
  ) {
    node.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in
      guard let channel = buffer.floatChannelData?[0] else { return }
      onSamples(Array(UnsafeBufferPointer(start: channel, count: Int(buffer.frameLength))), buffer.format.sampleRate)
    }
  }
}
