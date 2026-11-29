// Wire format between phone and hub. Spec: docs/protocol.md.
// Mirror of hub/aura_hub/protocol.py: change both together.

import Foundation

enum HubProtocol {
  static let version = 2

  enum Kind: UInt8 {
    case video = 1  // flags:u8 + one HEVC access unit (Annex-B)
    case photo = 2  // JPEG
    case audio = 3  // sample_rate:u32 + PCM16 mono
  }

  static let keyframeFlag: UInt8 = 0x01

  /// [kind:u8][sent_at_ms:u64 LE][payload]
  static func packet(_ kind: Kind, _ payload: Data) -> Data {
    var data = Data(capacity: 9 + payload.count)
    data.append(kind.rawValue)
    var sentAt = UInt64(Date().timeIntervalSince1970 * 1000).littleEndian
    withUnsafeBytes(of: &sentAt) { data.append(contentsOf: $0) }
    data.append(payload)
    return data
  }

  static func videoPayload(_ accessUnit: Data, keyframe: Bool) -> Data {
    var data = Data([keyframe ? keyframeFlag : 0])
    data.append(accessUnit)
    return data
  }

  /// Float samples in [-1, 1] -> sample_rate:u32 LE + PCM16 LE.
  static func audioPayload(_ samples: [Float], sampleRate: Double) -> Data {
    var data = Data(capacity: 4 + samples.count * 2)
    var rate = UInt32(sampleRate.rounded()).littleEndian
    withUnsafeBytes(of: &rate) { data.append(contentsOf: $0) }
    for sample in samples {
      var value = Int16(max(-1, min(1, sample)) * Float(Int16.max)).littleEndian
      withUnsafeBytes(of: &value) { data.append(contentsOf: $0) }
    }
    return data
  }
}

/// A command from the hub: {"cmd": "<name>", ...arguments}.
struct HubCommand {
  let name: String
  private let arguments: [String: Any]

  init?(json: String) {
    guard let data = json.data(using: .utf8),
      let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
      let name = object["cmd"] as? String
    else { return nil }
    self.name = name
    self.arguments = object
  }

  func string(_ key: String) -> String? { arguments[key] as? String }
  func int(_ key: String) -> Int? { arguments[key] as? Int }
  func bool(_ key: String) -> Bool? { arguments[key] as? Bool }
}
