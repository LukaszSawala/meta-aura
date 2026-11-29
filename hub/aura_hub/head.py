"""Head pose from the glasses' IMU, and the calibration that turns it into control percentages.

Axes, from Meta's BirdSpotter sample (Data/Location/GlassesAim.swift) and testbed L (HSTN, SDK 1.1.0):
- +Z forward, Y lateral, and up is +accel (the accelerometer reads the reaction to gravity).
- Testbed L reads (-9.7, -0.3, -0.8) looking level, so up is -X. Its 2026-11-29 calibration under the
  earlier "up is -accel" guess put full up at -45 deg, confirming the sign flip (axes version 2).
The SDK's orientation quaternion is ignored: its reference frame is undocumented.

Yaw (left/right) comes from the gyroscope integrated about the vertical, else from the compass.
Gyro units (assumed rad/s) and the sign of each axis do not affect control percentages:
calibration records where "full left/right/up/down" are, whatever the numbers.
"""

from __future__ import annotations

import math
from collections import deque

FORWARD = (0.0, 0.0, 1.0)
LATERAL = (0.0, 1.0, 0.0)
UP_SIGN = 1.0
AXES = 2  # stored with each calibration; version 1 used UP_SIGN = -1

STEPS = ("center", "up", "down", "left", "right")
PROMPTS = {
    "center": "Look straight ahead, then press.",
    "up": "Look all the way up, then press.",
    "down": "Now all the way down.",
    "left": "Now all the way left.",
    "right": "Now all the way right.",
}
AVERAGE_S = 0.5  # each pose is the mean of the samples in this window before the press
MIN_RANGE_DEG = 5.0  # a smaller swing is treated as a missed pose
MAX_GAP_S = 0.5  # longer sample gaps are not integrated (the rate is stale)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    n = math.sqrt(_dot(v, v))
    return None if n < 1e-6 else (v[0] / n, v[1] / n, v[2] / n)


def _flatten(v, up):
    along = _dot(v, up)
    return _unit((v[0] - along * up[0], v[1] - along * up[1], v[2] - along * up[2]))


def _wrap(degrees: float) -> float:
    return (degrees + 180.0) % 360.0 - 180.0


def up_vector(accel) -> tuple | None:
    return _unit(tuple(UP_SIGN * a for a in accel)) if accel else None


def pose(accel: list[float] | None, mag: list[float] | None = None) -> dict | None:
    """Degrees. pitch > 0: looking up. heading: 0 = magnetic north, 90 = east; None without a magnetometer."""
    up = up_vector(accel)
    if up is None:  # no data or free fall
        return None
    clamp = lambda x: max(-1.0, min(1.0, x))  # noqa: E731
    result = {
        "pitch": math.degrees(math.asin(clamp(_dot(FORWARD, up)))),
        "roll": math.degrees(math.asin(clamp(_dot(LATERAL, up)))),
        "heading": None,
    }
    if mag:
        north = _flatten(tuple(mag), up)
        aim = _flatten(FORWARD, up)
        if north and aim:
            east = _cross(north, up)
            result["heading"] = math.degrees(math.atan2(_dot(aim, east), _dot(aim, north))) % 360
    return result


def migrate(calibration: dict | None) -> dict:
    """A version 1 calibration had pitch, roll and gyro yaw negated."""
    calibration = dict(calibration or {})
    if calibration and calibration.get("axes") != AXES:
        for key in ("center_pitch", "center_roll", "up", "down", "left", "right"):
            if key in calibration:
                calibration[key] = -calibration[key]
        calibration.pop("center_heading", None)  # the compass heading was mirrored; re-center to set it
        calibration["axes"] = AXES
    return calibration


def axis(value: float, positive: float, negative: float) -> float:
    """-1..1: 1 at the `positive` extreme, -1 at the `negative` one (extremes are offsets from center)."""
    if value * positive > 0:
        return min(1.0, value / positive)
    if value * negative > 0:
        return -min(1.0, value / negative)
    return 0.0


class HeadTracker:
    """One phone's head pose, yaw estimate and calibration."""

    def __init__(self, calibration: dict | None = None) -> None:
        # center_pitch, center_roll, center_heading; up, down, left, right as offsets from center.
        self.calibration: dict = migrate(calibration)
        self.yaw = 0.0  # gyro-integrated degrees about the vertical; 0 at the last center
        self.yaw_source: str | None = None
        self._last_t: float | None = None
        self._last_rate: float | None = None  # deg/s about the vertical at _last_t
        self._last_up: tuple | None = None
        self.recent: deque[tuple[float, float, float, float | None]] = deque(maxlen=120)  # (t, pitch, roll, yaw)
        self.step: int | None = None  # index into STEPS while calibrating
        self.message = ""
        self._draft: dict = {}
        self._backup: tuple[dict, float] | None = None

    # --- samples ---

    def update(self, sample: dict, now: float) -> dict | None:
        """None when the sample has no accelerometer reading (a gyro-only sample still updates yaw)."""
        accel, gyro, mag = sample.get("accel"), sample.get("gyro"), sample.get("mag")
        t = sample["t_ms"] / 1000 if isinstance(sample.get("t_ms"), (int, float)) else now
        self._last_up = up_vector(accel) or self._last_up
        if gyro and self._last_up:
            self._integrate(math.degrees(_dot(gyro, self._last_up)), t)
        raw = pose(accel, mag)
        if raw is None:
            return None
        if gyro:
            self.yaw_source, yaw = "gyro", self.yaw
        elif raw["heading"] is not None:
            self.yaw_source = "compass"
            yaw = _wrap(raw["heading"] - self.calibration.get("center_heading", 0.0))
        else:
            self.yaw_source, yaw = None, None
        self.recent.append((now, raw["pitch"], raw["roll"], yaw))
        return {**raw, "yaw": None if yaw is None else round(_wrap(yaw), 1), "yaw_source": self.yaw_source,
                **self._outputs(raw["pitch"], raw["roll"], yaw)}

    def _integrate(self, rate: float, t: float) -> None:
        # Trapezoid rule: at 15-30 Hz a fast head turn spans few samples, and the rectangle rule
        # over- or under-counts each one depending on whether the turn speeds up or slows down.
        if self._last_t is not None and self._last_rate is not None and 0 < t - self._last_t <= MAX_GAP_S:
            self.yaw += (rate + self._last_rate) / 2 * (t - self._last_t)
        self._last_t, self._last_rate = t, rate

    def _outputs(self, pitch: float, roll: float, yaw: float | None) -> dict:
        c = self.calibration
        if "center_pitch" not in c:
            return {"rel": None, "control": None}
        rel = {"pitch": round(pitch - c["center_pitch"], 1), "roll": round(roll - c["center_roll"], 1),
               "yaw": None if yaw is None else round(_wrap(yaw), 1)}
        if not all(k in c for k in ("up", "down", "left", "right")):
            return {"rel": rel, "control": None}
        return {"rel": rel, "control": {
            "x": None if yaw is None else round(100 * axis(_wrap(yaw), c["right"], c["left"])),
            "y": round(100 * axis(rel["pitch"], c["up"], c["down"])),
        }}

    def _average(self, now: float) -> tuple[float, float, float | None] | None:
        window = [s for s in self.recent if now - s[0] <= AVERAGE_S]
        if not window:
            return None
        yaws = [s[3] for s in window if s[3] is not None]
        mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
        return mean([s[1] for s in window]), mean([s[2] for s in window]), (mean([_wrap(y) for y in yaws]) if yaws else None)

    # --- calibration ---

    @property
    def calibrated(self) -> bool:
        return all(k in self.calibration for k in ("center_pitch", "up", "down", "left", "right"))

    def summary(self) -> dict:
        return {"active": self.step is not None, "step": STEPS[self.step] if self.step is not None else None,
                "index": self.step, "total": len(STEPS), "message": self.message,
                "centered": "center_pitch" in self.calibration, "calibrated": self.calibrated,
                "calibrated_at": self.calibration.get("calibrated_at")}

    def start(self) -> str:
        self._backup = (dict(self.calibration), self.yaw)
        self.step, self._draft = 0, {}
        self.message = PROMPTS["center"]
        return self.message

    def cancel(self) -> str:
        if self.step is not None and self._backup:
            self.calibration, self.yaw = dict(self._backup[0]), self._backup[1]
        self.step = None
        self.message = "Calibration cancelled."
        return self.message

    def recenter(self, now: float) -> tuple[bool, str]:
        """Sets the current pose as straight ahead; keeps the up/down/left/right ranges."""
        average = self._average(now)
        if average is None:
            return False, "No head-tracking data. Start tracking first."
        pitch, roll, yaw = average
        self.calibration.update(center_pitch=round(pitch, 2), center_roll=round(roll, 2), axes=AXES)
        if yaw is not None:
            if self.yaw_source == "gyro":
                self.yaw -= yaw
            else:
                self.calibration["center_heading"] = round((self.calibration.get("center_heading", 0.0) + yaw) % 360, 2)
        self.recent.clear()  # older samples hold yaw relative to the previous center
        return True, "Centered."

    def confirm(self, now: float, stamp: str) -> tuple[bool, str]:
        """Records the pose of the current step. Returns (calibration finished, spoken message)."""
        if self.step is None:
            return False, ""
        name = STEPS[self.step]
        if name == "center":
            ok, message = self.recenter(now)
            if not ok:
                self.message = message
                return False, message
        else:
            average = self._average(now)
            if average is None:
                self.message = "No head-tracking data. " + PROMPTS[name]
                return False, self.message
            pitch, _, yaw = average
            if name in ("left", "right") and yaw is None:
                self.cancel()
                self.message = "No gyroscope or compass, so left and right cannot be measured."
                return False, self.message
            offset = pitch - self.calibration["center_pitch"] if name in ("up", "down") else yaw
            opposite = {"down": "up", "right": "left"}.get(name)
            if opposite and offset * self._draft[opposite] > 0:
                self.message = f"That was on the {opposite} side. {PROMPTS[name]}"
                return False, self.message
            if abs(offset) < MIN_RANGE_DEG:
                self.message = f"That was only {abs(offset):.0f} degrees from center. {PROMPTS[name]}"
                return False, self.message
            self._draft[name] = round(offset, 2)
        self.step += 1
        if self.step < len(STEPS):
            self.message = PROMPTS[STEPS[self.step]]
            return False, self.message
        self.calibration.update(self._draft, yaw_source=self.yaw_source, calibrated_at=stamp)
        self.step = None
        self.message = "Calibration done."
        return True, self.message
