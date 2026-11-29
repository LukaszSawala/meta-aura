"""End-to-end: a phone streams real HEVC, a dashboard watches it and sends commands."""

import asyncio
import json

import pytest

from aura_hub import protocol
from aura_hub.protocol import Kind
from aura_hub.server import Hub, build_app
from tools.fake_phone import FakePhone


@pytest.fixture
async def client(aiohttp_client, tmp_path):
    hub = Hub(tmp_path)
    return await aiohttp_client(build_app(hub))


async def hello(ws, phone_id="p1", version=protocol.VERSION):
    await ws.send_str(json.dumps({"type": "hello", "protocol": version, "phone_id": phone_id, "name": "Test"}))


async def next_matching(ws, predicate, timeout=5.0):
    async def loop():
        while True:
            message = await ws.receive()
            if predicate(message):
                return message
    return await asyncio.wait_for(loop(), timeout)


async def test_video_reaches_dashboard_as_preview(client):
    phone_ws = await client.ws_connect("/phone")
    await hello(phone_ws)
    dash = await client.ws_connect("/ui")
    await dash.send_str(json.dumps({"hub": "watch", "phone": "p1"}))

    fake = FakePhone("t")
    fake.state["resolution"] = "low"
    fake.open_encoder()
    for _ in range(30):
        for unit, keyframe in fake.next_access_unit():
            await phone_ws.send_bytes(protocol.pack(Kind.VIDEO, protocol.video_payload(unit, keyframe)))

    message = await next_matching(dash, lambda m: isinstance(m.data, bytes))
    packet = protocol.unpack(message.data)
    assert packet.kind == Kind.PREVIEW
    assert packet.payload[:2] == b"\xff\xd8"  # JPEG


async def test_command_relay_and_photo_saved(client, tmp_path):
    phone_ws = await client.ws_connect("/phone")
    await hello(phone_ws)
    dash = await client.ws_connect("/ui")
    await dash.send_str(json.dumps({"phone": "p1", "cmd": "photo", "settle_ms": 300}))

    command = await next_matching(phone_ws, lambda m: isinstance(m.data, str) and '"photo"' in m.data)
    assert json.loads(command.data) == {"cmd": "photo", "settle_ms": 300}

    await phone_ws.send_str(json.dumps({"type": "photo", "width": 1, "height": 1, "elapsed_ms": 900}))
    await phone_ws.send_bytes(protocol.pack(Kind.PHOTO, b"\xff\xd8jpeg"))
    saved = await next_matching(dash, lambda m: isinstance(m.data, str) and "photo_saved" in m.data)
    event = json.loads(saved.data)
    assert event["elapsed_ms"] == 900 and event["phone"] == "p1"
    assert len(list((tmp_path / "photos").glob("*.jpg"))) == 1


async def test_rejects_old_protocol(client):
    phone_ws = await client.ws_connect("/phone")
    await hello(phone_ws, version=1)
    message = await phone_ws.receive()
    assert message.type.name in ("CLOSE", "CLOSED")


async def test_clock_offset_corrects_network_latency(client):
    phone_ws = await client.ws_connect("/phone")
    await hello(phone_ws)
    skew = 5000  # phone clock 5 s ahead of the hub
    ping = await next_matching(phone_ws, lambda m: isinstance(m.data, str) and '"ping"' in m.data)
    hub_ms = json.loads(ping.data)["hub_ms"]
    await phone_ws.send_str(json.dumps({"type": "pong", "hub_ms": hub_ms, "phone_ms": protocol.now_ms() + skew}))

    fake = FakePhone("t")
    fake.state["resolution"] = "low"
    fake.open_encoder()
    unit, keyframe = fake.next_access_unit()[0]
    await phone_ws.send_bytes(protocol.pack(Kind.VIDEO, protocol.video_payload(unit, keyframe), protocol.now_ms() + skew))
    dash = await client.ws_connect("/ui")
    state = await next_matching(dash, lambda m: isinstance(m.data, str) and '"type": "hub"' in m.data and '"network_ms": ' in m.data and '"network_ms": null' not in m.data)
    stats = json.loads(state.data)["phones"][0]["stats"]
    # Without the correction this would read ~5000 ms; what remains is bounded by half the round trip.
    assert abs(stats["network_ms"]) <= stats["rtt_ms"] / 2 + 20


async def test_recording_uses_the_audio_rate(client, tmp_path):
    import wave

    phone_ws = await client.ws_connect("/phone")
    await hello(phone_ws)
    dash = await client.ws_connect("/ui")
    await dash.send_str("not json")  # must not close the dashboard
    await dash.send_str(json.dumps({"hub": "record", "phone": "p1", "on": True}))
    await asyncio.sleep(0.1)
    await phone_ws.send_bytes(protocol.pack(Kind.AUDIO, protocol.audio_payload(8000, b"\x00\x01" * 8000)))
    await asyncio.sleep(0.1)
    await dash.send_str(json.dumps({"hub": "record", "phone": "p1", "on": False}))
    await asyncio.sleep(0.1)
    (path,) = (tmp_path / "audio").glob("*.wav")
    with wave.open(str(path)) as recording:
        assert recording.getframerate() == 8000 and recording.getnframes() == 8000
    assert not dash.closed


async def test_gesture_binding_and_calibration_prompts(client, tmp_path):
    phone_ws = await client.ws_connect("/phone")
    await hello(phone_ws)
    dash = await client.ws_connect("/ui")
    await dash.send_str(json.dumps({"hub": "settings", "bindings": {"touch:1": "toggle_mic"}}))
    await asyncio.sleep(0.1)
    assert json.loads((tmp_path / "settings.json").read_text())["bindings"]["touch:1"] == "toggle_mic"

    await phone_ws.send_str(json.dumps({"type": "input", "gesture": "select", "source": "captouch"}))
    await next_matching(phone_ws, lambda m: isinstance(m.data, str) and '"mic_start"' in m.data)

    # During calibration the same tap confirms a pose instead of running its binding.
    await dash.send_str(json.dumps({"hub": "calibrate", "phone": "p1", "action": "start"}))
    said = await next_matching(phone_ws, lambda m: isinstance(m.data, str) and '"say"' in m.data)
    assert json.loads(said.data)["text"] == "Look straight ahead, then press."
    for _ in range(5):
        await phone_ws.send_str(json.dumps({"type": "motion", "accel": [-9.8, 0, 0], "gyro": [0, 0, 0], "t_ms": 1}))
    await phone_ws.send_str(json.dumps({"type": "input", "gesture": "select", "source": "captouch"}))
    said = await next_matching(phone_ws, lambda m: isinstance(m.data, str) and '"say"' in m.data)
    assert json.loads(said.data)["text"] == "Look all the way up, then press."
    assert not (tmp_path / "calibration.json").exists()  # saved only after all five poses
    (log,) = (tmp_path / "motion").glob("*.csv")
    await phone_ws.close()
    await asyncio.sleep(0.1)
    assert log.read_text().splitlines()[1].startswith("1,")  # raw samples recorded for offline analysis
