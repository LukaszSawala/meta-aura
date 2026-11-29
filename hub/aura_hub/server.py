"""HTTP + WebSocket server. Phones connect to /phone, dashboards to /ui, static files on /."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from aiohttp import WSMsgType, web

from . import gestures, head, protocol
from .protocol import Kind
from .storage import DataStore
from .video import VideoPipeline

log = logging.getLogger("aura_hub")

WEB_DIR = Path(__file__).resolve().parent / "web"
HELLO_TIMEOUT_S = 5
TICK_TASK = web.AppKey("tick", asyncio.Task)
HISTORY_EVERY_S = 30
CLOCK_SYNC_EVERY_S = 5
ACTIONS = ("photo", "toggle_stream", "toggle_mic", "recenter", "calibrate", "none")
DEFAULT_SETTINGS = {"preview_fps": 15, "bindings": gestures.DEFAULT_BINDINGS}
MOTION_HZ = 30  # gyro yaw is integrated between samples; more samples, less error on fast turns
SENSOR_OFF = (None, "off", "error", "unavailable", "ended")


def spawn(coro) -> asyncio.Task:
    """Background task whose exception is logged instead of silently dropped."""
    task = asyncio.ensure_future(coro)
    task.add_done_callback(lambda t: t.cancelled() or t.exception() is None or log.error(
        "background task failed", exc_info=t.exception()))
    return task


class Dashboard:
    """One browser tab. Previews are latest-wins so a slow tab never lags behind."""

    def __init__(self, ws: web.WebSocketResponse) -> None:
        self.ws = ws
        self.watching: str | None = None  # phone id whose media this tab receives
        self._queue: deque[str | bytes] = deque(maxlen=500)
        self._preview: bytes | None = None
        self._wake = asyncio.Event()

    def send(self, message: str | bytes) -> None:
        self._queue.append(message)
        self._wake.set()

    def send_preview(self, frame: bytes) -> None:
        self._preview = frame
        self._wake.set()

    async def run(self) -> None:
        while not self.ws.closed:
            await self._wake.wait()
            self._wake.clear()
            try:
                while self._queue:
                    message = self._queue.popleft()
                    if isinstance(message, bytes):
                        await self.ws.send_bytes(message)
                    else:
                        await self.ws.send_str(message)
                if self._preview is not None:
                    frame, self._preview = self._preview, None
                    await self.ws.send_bytes(frame)
            except (ConnectionResetError, RuntimeError):
                return


class Phone:
    """One connected iPhone bridge (one testbed)."""

    def __init__(self, hub: Hub, ws: web.WebSocketResponse, phone_id: str, name: str, address: str) -> None:
        self.hub = hub
        self.ws = ws
        self.id = phone_id
        self.name = name
        self.address = address
        self.status: dict = {}
        self.status_at = 0.0
        self.photo_meta: dict | None = None
        self.record_requested = False  # the WAV opens on the first audio packet, at its real rate
        self.recording = None
        self.recording_path: Path | None = None
        self.recording_rate: int | None = None
        self.history: deque[dict] = deque(maxlen=2000)
        self.history_at = 0.0
        self.video = VideoPipeline(self._on_preview, preview_fps=hub.settings["preview_fps"])
        self.stats = {"video_kbps": 0.0, "decoded_fps": 0.0, "network_ms": None, "decode_ms": None,
                      "rtt_ms": None, "size": None, "dropped": 0}
        # Phone clock minus hub clock, from the ping with the lowest round trip of the last 10.
        self.clock_samples: deque[tuple[float, float]] = deque(maxlen=10)
        self.clock_offset_ms: float | None = None
        self.clock_task = spawn(self._sync_clock())
        self.head = head.HeadTracker(hub.calibrations.get(phone_id))
        self.presses = gestures.PressCounter(lambda key: hub.run_gesture(self, key), lambda: hub.settings["bindings"])
        self.motion_log = None
        self._bytes = 0
        self._decoded_mark = 0
        self._window_start = time.monotonic()

    async def _on_preview(self, jpeg: bytes, width: int, height: int) -> None:
        self.hub.to_viewers(self.id, protocol.pack(Kind.PREVIEW, jpeg), preview=True)

    def update_stats(self) -> None:
        elapsed = max(time.monotonic() - self._window_start, 1e-3)
        self.stats["video_kbps"] = round(self._bytes * 8 / 1000 / elapsed)
        self.stats["decoded_fps"] = round((self.video.decoded - self._decoded_mark) / elapsed, 1)
        self.stats["size"] = self.video.size
        self.stats["dropped"] = self.video.dropped
        decode = self.video.pipeline_ms
        self.stats["decode_ms"] = round(decode) if decode is not None and self._bytes else None
        if self._bytes == 0:
            self.stats["network_ms"] = None
        self._bytes = 0
        self._decoded_mark = self.video.decoded
        self._window_start = time.monotonic()

    def summary(self) -> dict:
        age = round(time.time() - self.status_at, 1) if self.status_at else None
        return {"id": self.id, "name": self.name, "address": self.address, "status_age_s": age,
                "stats": self.stats, "recording": self.record_requested, "calibration": self.head.summary()}

    async def send(self, command: dict) -> None:
        if self.ws.closed:
            return
        try:
            await self.ws.send_str(json.dumps(command))
        except ConnectionError as exc:  # socket closing; its handler cleans up
            log.warning("%s: could not send %s (%s)", self.name, command.get("cmd"), exc)

    async def _sync_clock(self) -> None:
        while not self.ws.closed:
            await self.send({"cmd": "ping", "hub_ms": protocol.now_ms()})
            await asyncio.sleep(CLOCK_SYNC_EVERY_S)

    def _clock_sample(self, pong: dict) -> None:
        sent, phone_ms = pong.get("hub_ms"), pong.get("phone_ms")
        if not isinstance(sent, (int, float)) or not isinstance(phone_ms, (int, float)):
            return
        rtt = protocol.now_ms() - sent
        self.clock_samples.append((rtt, phone_ms - (sent + rtt / 2)))
        best_rtt, self.clock_offset_ms = min(self.clock_samples)
        self.stats["rtt_ms"] = round(best_rtt)

    def on_text(self, event: dict) -> None:
        kind = event.get("type")
        if kind == "pong":
            self._clock_sample(event)
            return
        if kind == "motion":
            if self.motion_log is None:
                self.motion_log = self.hub.store.open_motion_log(self.id)
            self.motion_log.write(event, protocol.now_ms())
            event = {**event, "head": self.head.update(event, time.monotonic())}
        elif kind == "status":
            self.status, self.status_at = event, time.time()
            self.hub.store.log_status(self.id, event, self.stats["video_kbps"], self.stats["decoded_fps"])
            self._record_history(event)
        elif kind == "photo":
            self.photo_meta = event
            return  # announced to dashboards once the JPEG arrives
        elif kind in ("error", "photo_error"):
            self.hub.note(f"{self.name}: {event.get('message')}", "error")
        elif kind == "capability":
            detail = f" ({event['detail']})" if event.get("detail") else ""
            failed = event.get("result") in ("error", "unavailable", "not_linked")
            self.hub.note(f"{self.name}: {event.get('name')} {event.get('result')}{detail}", "error" if failed else "info")
        elif kind == "input":
            raw = event.get("gesture")
            if raw and not raw.startswith("drag:"):
                self.hub.note(f"{self.name}: input {raw} ({event.get('source', '?')})")
                spawn(self.hub.on_gesture(self, raw, event.get("source")))
        elif kind == "said":
            self.hub.note(f"{self.name}: said \"{event.get('text')}\" via {event.get('route') or 'no audio output'}")
        self.hub.to_dashboards({**event, "phone": self.id})

    def on_binary(self, data: bytes) -> None:
        packet = protocol.unpack(data)
        if packet is None:
            return
        if packet.kind == Kind.VIDEO:
            keyframe, unit = protocol.parse_video(packet.payload)
            self._bytes += len(unit)
            if self.clock_offset_ms is not None:
                self.stats["network_ms"] = round(protocol.now_ms() - (packet.sent_at_ms - self.clock_offset_ms))
            self.video.submit(unit, keyframe)
        elif packet.kind == Kind.PHOTO:
            self._save_photo(packet.payload)
        elif packet.kind == Kind.AUDIO:
            rate, pcm = protocol.parse_audio(packet.payload)
            if self.record_requested:
                if rate != self.recording_rate:
                    self._close_recording()
                    self.recording, self.recording_path = self.hub.store.open_recording(self.id, rate)
                    self.recording_rate = rate
                    self.hub.note(f"{self.name}: recording mic to {self.recording_path.name} at {rate} Hz")
                self.recording.writeframes(pcm)
            self.hub.to_viewers(self.id, data)

    def _save_photo(self, jpeg: bytes) -> None:
        meta, self.photo_meta = self.photo_meta or {}, None
        path = self.hub.store.save_photo(self.id, jpeg)
        event = {**meta, "type": "photo_saved", "phone": self.id, "url": f"/data/photos/{path.name}",
                 "bytes": len(jpeg), "t": protocol.now_ms()}
        took = f", {meta['elapsed_ms']} ms after request" if meta.get("elapsed_ms") is not None else ""
        self.hub.note(f"{self.name}: photo {meta.get('width', '?')}x{meta.get('height', '?')}, {len(jpeg) // 1024} KB{took}")
        self.hub.to_dashboards(event)

    def _record_history(self, status: dict) -> None:
        if time.time() - self.history_at < HISTORY_EVERY_S:
            return
        self.history_at = time.time()
        point = {"t": protocol.now_ms(), "glasses": status.get("glasses", {}).get("battery"),
                 "phone": status.get("handset", {}).get("battery"), "stream": status.get("stream")}
        self.history.append(point)
        self.hub.to_dashboards({"type": "history_point", "phone": self.id, "point": point})

    def set_recording(self, on: bool) -> None:
        self.record_requested = on
        if on and self.recording is None:
            self.hub.note(f"{self.name}: recording starts with the next mic audio")
        if not on:
            self._close_recording()

    def _close_recording(self) -> None:
        if self.recording is not None:
            self.recording.close()
            self.recording = None
            self.recording_rate = None
            self.hub.note(f"{self.name}: saved {self.recording_path.name}")

    def close(self) -> None:
        if self.motion_log is not None:
            self.motion_log.close()
        self.clock_task.cancel()
        self.video.close()
        self.set_recording(False)


class Hub:
    def __init__(self, data_dir: Path) -> None:
        self.store = DataStore(data_dir)
        self.phones: dict[str, Phone] = {}
        self.dashboards: set[Dashboard] = set()
        saved = self.store.read_json("settings.json")
        self.settings = {**DEFAULT_SETTINGS, **{k: v for k, v in saved.items() if k in DEFAULT_SETTINGS}}
        self.settings["bindings"] = gestures.migrate(self.settings["bindings"])
        self.calibrations: dict[str, dict] = self.store.read_json("calibration.json")
        self.seen: set[str] = set()  # gesture keys that fired since the hub started
        self.other: dict[str, str | None] = {}  # raw gestures outside the catalog -> source
        self.events: deque[dict] = deque(maxlen=300)

    # --- fan-out ---

    def to_dashboards(self, event: dict) -> None:
        text = json.dumps(event)
        for dashboard in self.dashboards:
            dashboard.send(text)

    def to_viewers(self, phone_id: str, data: bytes, preview: bool = False) -> None:
        for dashboard in self.dashboards:
            if dashboard.watching == phone_id:
                dashboard.send_preview(data) if preview else dashboard.send(data)

    def note(self, text: str, level: str = "info") -> None:
        entry = {"type": "log", "level": level, "text": text, "t": protocol.now_ms()}
        self.events.append(entry)
        getattr(log, "error" if level == "error" else "info")(text)
        self.to_dashboards(entry)

    def state(self) -> dict:
        return {"type": "hub", "settings": self.settings, "actions": ACTIONS, "gestures": self.gesture_groups(),
                "phones": [p.summary() for p in self.phones.values()]}

    def gesture_groups(self) -> list[dict]:
        groups = [{"group": name, "items": [{"key": k, "label": label, "basic": basic, "seen": k in self.seen}
                                            for k, label, basic in items]}
                  for name, items in gestures.CATALOG.items()]
        other = {**{k: None for k in self.settings["bindings"] if k not in gestures.KNOWN}, **self.other}
        if other:
            groups.append({"group": "Other", "items": [
                {"key": k, "label": k + (f" ({other[k]})" if other[k] else ""), "basic": False, "seen": k in self.seen}
                for k in sorted(other)]})
        return groups

    # --- phones ---

    async def handle_phone(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=10, max_msg_size=32 * 1024 * 1024)
        await ws.prepare(request)
        try:
            hello = json.loads((await ws.receive(timeout=HELLO_TIMEOUT_S)).data)
        except (asyncio.TimeoutError, TypeError, ValueError):
            await ws.close(message=b"expected hello")
            return ws
        if hello.get("type") != "hello" or hello.get("protocol") != protocol.VERSION:
            await ws.close(message=f"protocol {protocol.VERSION} required".encode())
            self.note(f"rejected a phone speaking protocol {hello.get('protocol')}; this hub needs "
                      f"{protocol.VERSION}: rebuild AuraBridge from this repo", "error")
            return ws

        phone_id = str(hello.get("phone_id") or request.remote)
        if (old := self.phones.pop(phone_id, None)) is not None:
            old.close()
            await old.ws.close()
        phone = Phone(self, ws, phone_id, str(hello.get("name") or phone_id), request.remote or "?")
        self.phones[phone_id] = phone
        self.note(f"{phone.name} connected from {phone.address}")
        self.to_dashboards(self.state())
        await phone.send({"cmd": "status"})
        try:
            async for message in ws:
                try:
                    if message.type == WSMsgType.TEXT:
                        phone.on_text(json.loads(message.data))
                    elif message.type == WSMsgType.BINARY:
                        phone.on_binary(message.data)
                except Exception:  # one bad message must not drop the phone
                    log.exception("%s: bad message", phone.name)
        finally:
            if self.phones.get(phone_id) is phone:
                del self.phones[phone_id]
                phone.close()
                self.note(f"{phone.name} disconnected", "warn")
                self.to_dashboards(self.state())
        return ws

    async def on_gesture(self, phone: Phone, raw: str, source: str | None) -> None:
        kind = gestures.classify(raw, source)
        if kind is None:
            return
        if phone.head.step is not None:
            return await self.calibrate(phone, "confirm")  # during calibration any press confirms the pose
        if isinstance(kind, tuple):
            return await phone.presses.press(*kind)
        if kind not in gestures.KNOWN and kind not in self.other:
            self.other[kind] = source
        await self.run_gesture(phone, kind)

    async def run_gesture(self, phone: Phone, key: str) -> None:
        if key not in self.seen:
            self.seen.add(key)
            self.to_dashboards(self.state())
        action = self.settings["bindings"].get(key, "none")
        self.to_dashboards({"type": "gesture", "phone": phone.id, "key": key, "action": action})
        if action != "none":
            self.note(f"{phone.name}: {key} → {action}")
        if action == "photo":
            await phone.send({"cmd": "photo"})
        elif action == "toggle_stream":
            streaming = phone.status.get("stream") == "streaming"
            await phone.send({"cmd": "stop_stream" if streaming else "start_stream"})
        elif action == "toggle_mic":
            await phone.send({"cmd": "mic_stop" if phone.status.get("mic") else "mic_start"})
        elif action in ("recenter", "calibrate"):
            await self.calibrate(phone, "recenter" if action == "recenter" else "start")

    async def calibrate(self, phone: Phone, action: str) -> None:
        tracker, now = phone.head, time.monotonic()
        if action == "start":
            sensors = phone.status.get("sensors", {})
            if sensors.get("motion") in SENSOR_OFF:
                await phone.send({"cmd": "motion_start", "hz": MOTION_HZ})
            if sensors.get("inputs") in SENSOR_OFF:
                await phone.send({"cmd": "inputs_start"})
            message = tracker.start()
        elif action == "confirm":
            finished, message = tracker.confirm(now, datetime.now().isoformat(timespec="minutes"))
            if finished:
                self._save_calibration(phone)
        elif action == "cancel":
            message = tracker.cancel()
        elif action == "recenter":
            ok, message = tracker.recenter(now)
            if ok:
                self._save_calibration(phone)
        else:
            return
        if message:
            self.note(f"{phone.name}: {message}")
            await phone.send({"cmd": "say", "text": message})
        self.to_dashboards(self.state())

    def _save_calibration(self, phone: Phone) -> None:
        self.calibrations[phone.id] = phone.head.calibration
        self.store.write_json("calibration.json", self.calibrations)

    # --- dashboards ---

    async def handle_dashboard(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        dashboard = Dashboard(ws)
        self.dashboards.add(dashboard)
        writer = asyncio.ensure_future(dashboard.run())
        dashboard.send(json.dumps(self.state()))
        for entry in list(self.events)[-80:]:
            dashboard.send(json.dumps(entry))
        for phone in self.phones.values():
            dashboard.send(json.dumps({"type": "history", "phone": phone.id, "points": list(phone.history)}))
            if phone.status:
                dashboard.send(json.dumps({**phone.status, "phone": phone.id}))
        try:
            async for message in ws:
                if message.type != WSMsgType.TEXT:
                    continue
                try:
                    await self.on_dashboard(dashboard, json.loads(message.data))
                except Exception:  # one bad message must not drop the dashboard
                    log.exception("bad dashboard message: %.200s", message.data)
        finally:
            self.dashboards.discard(dashboard)
            writer.cancel()
        return ws

    async def on_dashboard(self, dashboard: Dashboard, message: dict) -> None:
        phone = self.phones.get(message.get("phone", ""))
        if "cmd" in message:
            if phone is None:
                self.note(f"no phone {message.get('phone')!r} for command {message['cmd']}", "warn")
                return
            await phone.send({k: v for k, v in message.items() if k != "phone"})
        elif message.get("hub") == "watch":
            dashboard.watching = message.get("phone")
        elif message.get("hub") == "settings":
            if isinstance(message.get("preview_fps"), (int, float)):
                self.settings["preview_fps"] = max(1, min(30, message["preview_fps"]))
            if isinstance(message.get("bindings"), dict):
                bindings = {**self.settings["bindings"], **message["bindings"]}
                self.settings["bindings"] = {g: a for g, a in bindings.items() if a in ACTIONS and a != "none"}
            for p in self.phones.values():
                p.video.preview_fps = float(self.settings["preview_fps"])
            self.store.write_json("settings.json", self.settings)
            self.to_dashboards(self.state())
        elif message.get("hub") == "calibrate" and phone is not None:
            await self.calibrate(phone, str(message.get("action")))
        elif message.get("hub") == "record" and phone is not None:
            phone.set_recording(bool(message.get("on")))
            self.to_dashboards(self.state())

    # --- housekeeping ---

    async def tick(self) -> None:
        while True:
            await asyncio.sleep(1)
            for phone in self.phones.values():
                phone.update_stats()
            self.to_dashboards(self.state())


def build_app(hub: Hub) -> web.Application:
    app = web.Application()

    async def index(_: web.Request) -> web.FileResponse:
        return web.FileResponse(WEB_DIR / "index.html")

    app.router.add_get("/", index)
    app.router.add_get("/phone", hub.handle_phone)
    app.router.add_get("/ui", hub.handle_dashboard)
    app.router.add_static("/static", WEB_DIR)
    app.router.add_static("/data", hub.store.root)

    async def start(app: web.Application) -> None:
        app[TICK_TASK] = asyncio.ensure_future(hub.tick())

    async def stop(app: web.Application) -> None:
        app[TICK_TASK].cancel()
        for phone in list(hub.phones.values()):
            phone.close()
        hub.store.close()

    app.on_startup.append(start)
    app.on_cleanup.append(stop)
    return app
