"""Head pose (pitch, roll, compass heading) from the glasses' accelerometer and magnetometer.

Axes measured on real glasses, not documented by Meta:
- +Z forward, Y lateral: Meta's BirdSpotter sample (Data/Location/GlassesAim.swift).
- Up is -accel: testbed L (HSTN, SDK 1.1.0) read (-9.7, -0.3, -0.8) looking level on 2026-11-29.
The SDK's orientation quaternion is ignored: its reference frame is undocumented.
"""

from __future__ import annotations

import math

FORWARD = (0.0, 0.0, 1.0)
LATERAL = (0.0, 1.0, 0.0)
UP_SIGN = -1.0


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


def pose(accel: list[float] | None, mag: list[float] | None = None) -> dict | None:
    """Degrees. pitch > 0: looking up. heading: 0 = magnetic north, 90 = east; None without a magnetometer."""
    if not accel:
        return None
    up = _unit(tuple(UP_SIGN * a for a in accel))
    if up is None:  # free fall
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
