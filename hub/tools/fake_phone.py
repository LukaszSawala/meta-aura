"""Simulated iPhone bridge: speaks protocol v2 with real HEVC video, so the hub and
dashboard can be developed and tested without glasses.

    uv run python -m tools.fake_phone                      # connects to ws://127.0.0.1:8765/phone
    uv run python -m tools.fake_phone --url ws://HOST:8765/phone --name "Test rig"
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import math
import uuid
from fractions import Fraction

import aiohttp
import av
import numpy as np

from aura_hub import protocol
from aura_hub.protocol import Kind

SIZES = {"low": (360, 640), "medium": (504, 896), "high": (720, 1280)}


class FakePhone:
    def __init__(self, name: str) -> None:
        self.name = name
        self.id = f"fake-{uuid.uuid4().hex[:6]}"
        self.state = {"session": "idle", "stream": "stopped", "resolution": "high", "fps": 24, "mic": False,
                      "motion": "off", "inputs": "off"}
        self.encoder: av.CodecContext | None = None
        self.frame_index = 0

    def status(self) -> dict:
        s = self.state
        return {
            "type": "status", "session": s["session"], "stream": s["stream"], "resolution": s["resolution"],
            "fps": s["fps"], "mic": s["mic"], "photo_pending": False,
            "glasses": {"available": True, "name": "Simulated HSTN", "link": "connected", "battery": 81,
                        "charging": "notCharging", "thermal": "nominal", "worn": "donned"},
            "handset": {"battery": 64, "charging": False, "low_power": False, "app": "background"},
            "sensors": {"motion_linked": True, "inputs_linked": True, "motion": s["motion"], "inputs": s["inputs"],
                        "motion_samples": 120 if s["motion"] == "started" else 0},
        }

    def open_encoder(self) -> None:
        width, height = SIZES[self.state["resolution"]]
        encoder = av.CodecContext.create("libx265", "w")
        encoder.width, encoder.height, encoder.pix_fmt = width, height, "yuv420p"
        encoder.time_base = Fraction(1, self.state["fps"])
        encoder.options = {"x265-params": f"keyint={self.state['fps']}:bframes=0:repeat-headers=1:log-level=error",
                           "preset": "ultrafast", "tune": "zerolatency"}
        self.encoder = encoder

    def next_access_unit(self) -> list[tuple[bytes, bool]]:
        assert self.encoder is not None
        width, height = self.encoder.width, self.encoder.height
        t = self.frame_index / self.state["fps"]
        image = np.zeros((height, width, 3), np.uint8)
        image[..., 0] = 18
        image[..., 1] = 20
        image[..., 2] = 28
        cx = int(width / 2 + width * 0.3 * math.sin(t * 1.3))
        cy = int(height / 2 + height * 0.2 * math.cos(t * 0.9))
        yy, xx = np.ogrid[:height, :width]
        image[(xx - cx) ** 2 + (yy - cy) ** 2 < (width // 6) ** 2] = (90, 160, 255)
        frame = av.VideoFrame.from_ndarray(image, format="rgb24").reformat(format="yuv420p")
        frame.pts = self.frame_index
        self.frame_index += 1
        return [(bytes(p), p.is_keyframe) for p in self.encoder.encode(frame)]

    async def run(self, url: str) -> None:
        async with aiohttp.ClientSession() as http, http.ws_connect(url) as ws:
            await ws.send_str(json.dumps({"type": "hello", "protocol": protocol.VERSION,
                                          "phone_id": self.id, "name": self.name}))
            print(f"{self.name} ({self.id}) connected to {url}")
            producer = asyncio.ensure_future(self.produce(ws))
            try:
                async for message in ws:
                    if message.type == aiohttp.WSMsgType.TEXT:
                        await self.handle(ws, json.loads(message.data))
            finally:
                producer.cancel()

    async def produce(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        tick = 0
        while True:
            tick += 1
            s = self.state
            if s["stream"] == "streaming":
                if self.encoder is None:
                    self.open_encoder()
                for unit, keyframe in self.next_access_unit():
                    await ws.send_bytes(protocol.pack(Kind.VIDEO, protocol.video_payload(unit, keyframe)))
            if s["mic"]:
                samples = np.arange(800) / 16000
                pcm = (np.sin(2 * math.pi * 330 * samples + tick) * 6000).astype("<i2").tobytes()
                await ws.send_bytes(protocol.pack(Kind.AUDIO, protocol.audio_payload(16000, pcm)))
            if s["motion"] == "started":
                angle = tick / 40
                # Glasses frame (aura_hub/head.py): gravity on -X when level, +Z forward; head nods +-20 deg.
                pitch = math.radians(20 * math.sin(angle))
                accel = [-9.8 * math.cos(pitch), 0.0, -9.8 * math.sin(pitch)]
                await ws.send_str(json.dumps({"type": "motion", "source": "glasses", "accel": accel}))
            if tick % 48 == 0:
                await ws.send_str(json.dumps(self.status()))
            await asyncio.sleep(1 / s["fps"] if s["stream"] == "streaming" else 0.05)

    async def handle(self, ws: aiohttp.ClientWebSocketResponse, command: dict) -> None:
        name, s = command.get("cmd"), self.state
        if name == "ping":
            await ws.send_str(json.dumps({"type": "pong", "hub_ms": command["hub_ms"], "phone_ms": protocol.now_ms()}))
            return
        if name == "start_session":
            s["session"] = "started"
        elif name == "stop_session":
            s.update(session="stopped", stream="stopped")
        elif name in ("start_stream", "set_stream"):
            s["resolution"] = command.get("resolution", s["resolution"])
            s["fps"] = command.get("fps", s["fps"])
            self.encoder = None
            if name == "start_stream" or s["stream"] == "streaming":
                s.update(session="started", stream="streaming")
        elif name == "stop_stream":
            s["stream"] = "stopped"
        elif name == "photo":
            await ws.send_str(json.dumps({"type": "photo_started", "one_shot": s["stream"] != "streaming"}))
            await asyncio.sleep(0.4)
            image = av.VideoFrame.from_ndarray(np.full((1440, 1080, 3), 120, np.uint8), format="rgb24").to_image()
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG")
            await ws.send_str(json.dumps({"type": "photo", "source": "hub", "one_shot": s["stream"] != "streaming",
                                          "elapsed_ms": 1200, "width": 1080, "height": 1440}))
            await ws.send_bytes(protocol.pack(Kind.PHOTO, buffer.getvalue()))
        elif name in ("mic_start", "mic_stop"):
            s["mic"] = name == "mic_start"
        elif name in ("motion_start", "motion_stop"):
            s["motion"] = "started" if name == "motion_start" else "off"
            await ws.send_str(json.dumps({"type": "capability", "name": "motion", "result": s["motion"]}))
        elif name in ("inputs_start", "inputs_stop"):
            s["inputs"] = "active" if name == "inputs_start" else "off"
            if name == "inputs_start":
                await ws.send_str(json.dumps({"type": "input", "event": "capture(shortPress, captureButton)",
                                              "capture_short_press": True}))
        await ws.send_str(json.dumps(self.status()))


def main() -> None:
    parser = argparse.ArgumentParser(prog="fake-phone", description="Simulated glasses + iPhone bridge")
    parser.add_argument("--url", default="ws://127.0.0.1:8765/phone")
    parser.add_argument("--name", default="Simulator")
    args = parser.parse_args()
    asyncio.run(FakePhone(args.name).run(args.url))


if __name__ == "__main__":
    main()
