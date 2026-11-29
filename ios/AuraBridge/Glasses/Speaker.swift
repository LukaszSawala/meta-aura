// Spoken prompts through iOS text-to-speech. iOS plays them on the current audio output,
// which is the glasses while they are the connected Bluetooth audio device.
// (MWDATSpeech in SDK 1.1.0 is speech recognition only; it cannot speak.)

import AVFoundation

@MainActor
final class Speaker {
  private let synthesizer = AVSpeechSynthesizer()

  /// Returns the output iOS chose, e.g. "Oakley Meta HSTN (BluetoothA2DPOutput)", so the hub can log where it played.
  /// `microphoneRunning`: the mic owns the audio session (glasses HFP); speaking then uses that route unchanged.
  func say(_ text: String, microphoneRunning: Bool) throws -> String {
    let audio = AVAudioSession.sharedInstance()
    if !microphoneRunning {
      try audio.setCategory(.playback, mode: .spokenAudio, options: [.mixWithOthers])
      try audio.setActive(true)
    }
    synthesizer.stopSpeaking(at: .immediate)  // the newest prompt replaces an unfinished one
    synthesizer.speak(AVSpeechUtterance(string: text))
    return audio.currentRoute.outputs.map { "\($0.portName) (\($0.portType.rawValue))" }.joined(separator: ", ")
  }
}
