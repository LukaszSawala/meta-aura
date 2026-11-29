// Converts the SDK's compressed frames (hvc1: length-prefixed NAL units, parameter sets in
// the format description) into Annex-B access units that any HEVC decoder accepts.

import CoreMedia
import Foundation

enum HEVCPacketizer {
  private static let startCode: [UInt8] = [0, 0, 0, 1]
  /// IRAP NAL types (BLA, IDR, CRA): a decoder can start here. Meta's CameraAccess sample detects
  /// keyframes the same way instead of trusting sample attachments.
  private static let keyframeTypes: ClosedRange<UInt8> = 16...21

  /// Keyframes are prefixed with VPS/SPS/PPS so the hub can start decoding at any keyframe.
  static func accessUnit(from sample: CMSampleBuffer) -> (data: Data, keyframe: Bool)? {
    guard let block = CMSampleBufferGetDataBuffer(sample),
      let format = CMSampleBufferGetFormatDescription(sample)
    else { return nil }

    var lengthSize: Int32 = 4
    var parameterSetCount = 0
    CMVideoFormatDescriptionGetHEVCParameterSetAtIndex(
      format, parameterSetIndex: 0, parameterSetPointerOut: nil, parameterSetSizeOut: nil,
      parameterSetCountOut: &parameterSetCount, nalUnitHeaderLengthOut: &lengthSize)

    let length = CMBlockBufferGetDataLength(block)
    var bytes = [UInt8](repeating: 0, count: length)
    guard CMBlockBufferCopyDataBytes(block, atOffset: 0, dataLength: length, destination: &bytes) == noErr else {
      return nil
    }

    var units: [Range<Int>] = []
    var keyframe = false
    let prefix = Int(lengthSize)
    var offset = 0
    while offset + prefix <= length {
      var nalSize = 0
      for i in 0..<prefix { nalSize = (nalSize << 8) | Int(bytes[offset + i]) }
      offset += prefix
      guard nalSize > 0, offset + nalSize <= length else { return nil }
      if keyframeTypes.contains((bytes[offset] >> 1) & 0x3F) { keyframe = true }
      units.append(offset..<offset + nalSize)
      offset += nalSize
    }

    var output = Data()
    if keyframe {
      for index in 0..<parameterSetCount {
        var pointer: UnsafePointer<UInt8>?
        var size = 0
        guard
          CMVideoFormatDescriptionGetHEVCParameterSetAtIndex(
            format, parameterSetIndex: index, parameterSetPointerOut: &pointer, parameterSetSizeOut: &size,
            parameterSetCountOut: nil, nalUnitHeaderLengthOut: nil) == noErr,
          let pointer
        else { return nil }
        output.append(contentsOf: startCode)
        output.append(pointer, count: size)
      }
    }
    for unit in units {
      output.append(contentsOf: startCode)
      output.append(contentsOf: bytes[unit])
    }
    return (output, keyframe)
  }
}
