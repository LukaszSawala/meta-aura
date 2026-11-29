from aura_hub import protocol
from aura_hub.protocol import Kind


def test_video_round_trip():
    data = protocol.pack(Kind.VIDEO, protocol.video_payload(b"\x00\x00\x00\x01unit", keyframe=True), sent_at_ms=42)
    packet = protocol.unpack(data)
    assert packet is not None and packet.kind == Kind.VIDEO and packet.sent_at_ms == 42
    assert protocol.parse_video(packet.payload) == (True, b"\x00\x00\x00\x01unit")


def test_audio_round_trip():
    packet = protocol.unpack(protocol.pack(Kind.AUDIO, protocol.audio_payload(16000, b"\x01\x02")))
    assert protocol.parse_audio(packet.payload) == (16000, b"\x01\x02")


def test_rejects_short_and_unknown():
    assert protocol.unpack(b"\x01") is None
    assert protocol.unpack(protocol.HEADER.pack(99, 0)) is None
