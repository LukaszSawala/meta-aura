"""Everything the hub writes to disk lives under one data directory."""

from __future__ import annotations

import csv
import json
import wave
from datetime import datetime
from pathlib import Path

TELEMETRY_FIELDS = [
    "time", "phone", "session", "stream", "resolution", "fps", "mic",
    "glasses_battery", "glasses_charging", "glasses_thermal", "glasses_worn", "glasses_link",
    "phone_battery", "phone_charging", "phone_app", "video_kbps", "decoded_fps", "motion", "inputs",
]


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


class DataStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.photos = root / "photos"
        self.audio = root / "audio"
        for path in (self.root, self.photos, self.audio):
            path.mkdir(parents=True, exist_ok=True)
        telemetry = root / "telemetry.csv"
        is_new = not telemetry.exists()
        self._csv_file = telemetry.open("a", newline="", encoding="utf-8")
        self._csv = csv.DictWriter(self._csv_file, fieldnames=TELEMETRY_FIELDS, extrasaction="ignore")
        if is_new:
            self._csv.writeheader()

    def save_photo(self, phone: str, jpeg: bytes) -> Path:
        path = self.photos / f"{stamp()}_{phone}.jpg"
        path.write_bytes(jpeg)
        return path

    def log_status(self, phone: str, status: dict, video_kbps: float, decoded_fps: float) -> None:
        glasses, handset, sensors = status.get("glasses", {}), status.get("handset", {}), status.get("sensors", {})
        self._csv.writerow({
            "time": datetime.now().isoformat(timespec="seconds"),
            "phone": phone,
            "session": status.get("session"),
            "stream": status.get("stream"),
            "resolution": status.get("resolution"),
            "fps": status.get("fps"),
            "mic": status.get("mic"),
            "glasses_battery": glasses.get("battery"),
            "glasses_charging": glasses.get("charging"),
            "glasses_thermal": glasses.get("thermal"),
            "glasses_worn": glasses.get("worn"),
            "glasses_link": glasses.get("link"),
            "phone_battery": handset.get("battery"),
            "phone_charging": handset.get("charging"),
            "phone_app": handset.get("app"),
            "video_kbps": round(video_kbps),
            "decoded_fps": round(decoded_fps, 1),
            "motion": sensors.get("motion"),
            "inputs": sensors.get("inputs"),
        })
        self._csv_file.flush()

    def open_recording(self, phone: str, sample_rate: int) -> tuple[wave.Wave_write, Path]:
        path = self.audio / f"{stamp()}_{phone}.wav"
        recording = wave.open(str(path), "wb")
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(sample_rate)
        return recording, path

    def read_json(self, name: str) -> dict:
        """Settings and calibration that survive a hub restart; {} if missing or unreadable."""
        try:
            value = json.loads((self.root / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}

    def write_json(self, name: str, value: dict) -> None:
        temporary = self.root / f"{name}.tmp"
        temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
        temporary.replace(self.root / name)  # a crash mid-write leaves the old file intact

    def close(self) -> None:
        self._csv_file.close()
