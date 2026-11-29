"""Wire format between phone, hub and dashboard. Spec: docs/protocol.md.

Mirror of ios/AuraBridge/Hub/HubProtocol.swift: change both together.
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from enum import IntEnum

VERSION = 3

HEADER = struct.Struct("<BQ")  # kind:u8, sent_at_ms:u64 (sender's wall clock)
VIDEO_FLAGS = struct.Struct("<B")
AUDIO_RATE = struct.Struct("<I")
KEYFRAME = 0x01


class Kind(IntEnum):
    VIDEO = 1  # phone -> hub: flags:u8 + one HEVC access unit (Annex-B)
    PHOTO = 2  # phone -> hub: JPEG
    AUDIO = 3  # phone -> hub -> dashboard: sample_rate:u32 + PCM16 mono
    PREVIEW = 4  # hub -> dashboard: JPEG of the latest decoded frame


@dataclass(frozen=True)
class Packet:
    kind: Kind
    sent_at_ms: int
    payload: bytes


def now_ms() -> int:
    return int(time.time() * 1000)


def pack(kind: Kind, payload: bytes, sent_at_ms: int | None = None) -> bytes:
    return HEADER.pack(kind, now_ms() if sent_at_ms is None else sent_at_ms) + payload


def unpack(data: bytes) -> Packet | None:
    if len(data) < HEADER.size:
        return None
    kind, sent_at = HEADER.unpack_from(data)
    try:
        return Packet(Kind(kind), sent_at, data[HEADER.size :])
    except ValueError:
        return None


def video_payload(access_unit: bytes, keyframe: bool) -> bytes:
    return VIDEO_FLAGS.pack(KEYFRAME if keyframe else 0) + access_unit


def parse_video(payload: bytes) -> tuple[bool, bytes]:
    (flags,) = VIDEO_FLAGS.unpack_from(payload)
    return bool(flags & KEYFRAME), payload[VIDEO_FLAGS.size :]


def audio_payload(sample_rate: int, pcm16: bytes) -> bytes:
    return AUDIO_RATE.pack(sample_rate) + pcm16


def parse_audio(payload: bytes) -> tuple[int, bytes]:
    (rate,) = AUDIO_RATE.unpack_from(payload)
    return rate, payload[AUDIO_RATE.size :]
