"""Glasses gestures: the fixed list the dashboard shows, and raw phone events turned into it.

The phone reports what the SDK reports (`capture:shortPress`, `select`, `nav:up`, ...). The hub
adds repeat counting, so "triple" works even if the glasses only report single and double presses.
Which raw events the HSTN sends for each touchpad action is unverified (status.md T14).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

REPEAT_WINDOW_S = 0.4  # presses closer than this add up; untested against human timing
MAX_COUNT = 3

# (key, label, shown without "+")
CATALOG = {
    "Capture button": [
        ("button:1", "click", True), ("button:2", "double click", True), ("button:hold", "hold", True),
        ("button:3", "triple click", False),
    ],
    "Touchpad": [
        ("touch:1", "tap", True), ("touch:2", "double tap", True), ("touch:hold", "tap and hold", True),
        ("touch:3", "triple tap", False),
        ("swipe:up", "swipe up", False), ("swipe:down", "swipe down", False),
        ("swipe:left", "swipe left", False), ("swipe:right", "swipe right", False),
    ],
}
KNOWN = {key for items in CATALOG.values() for key, _, _ in items}
DEFAULT_BINDINGS = {"button:1": "photo"}


def classify(raw: str, source: str | None) -> tuple[str, int] | str | None:
    """(target, presses) for a press to count, a final gesture key, or None to ignore.

    `target` is "button" or "touch"; presses are summed into button:N / touch:N.
    Unrecognised raw gestures pass through unchanged so they can still be bound.
    """
    target = "touch" if source == "captouch" else "button"
    kind, _, detail = raw.partition(":")
    if kind == "drag" or raw == "back":
        return None  # continuous, or owned by the system
    if raw == "select":
        return ("touch", 1)
    if kind == "nav":
        return f"swipe:{detail}"
    if kind == "capture":
        if detail == "shortPress":
            return (target, 1)
        if detail == "doublePress":
            return (target, 2)
        if detail in ("hold", "longPress"):
            return f"{target}:hold"
    return raw


def migrate(bindings: dict) -> dict:
    """Protocol-3 hubs stored raw SDK names as keys."""
    renamed = {"capture:shortPress": "button:1", "capture:doublePress": "button:2", "capture:hold": "button:hold",
               "select": "touch:1"}
    return {renamed.get(k, k): v for k, v in bindings.items()}


class PressCounter:
    """Adds up quick repeat presses per target; fires once the count is final.

    A press fires at once when no binding needs a higher count; otherwise it waits
    REPEAT_WINDOW_S for another press. Unbound double/triple therefore add no delay.
    """

    def __init__(self, fire: Callable[[str], Awaitable[None]], bindings: Callable[[], dict]) -> None:
        self._fire = fire
        self._bindings = bindings
        self._count: dict[str, int] = {}
        self._timers: dict[str, asyncio.TimerHandle] = {}

    async def press(self, target: str, presses: int) -> None:
        if timer := self._timers.pop(target, None):
            timer.cancel()
        count = min(self._count.get(target, 0) + presses, MAX_COUNT)
        self._count[target] = count
        bound = self._bindings()
        if not any(f"{target}:{n}" in bound for n in range(count + 1, MAX_COUNT + 1)):
            return await self._flush(target)
        loop = asyncio.get_running_loop()
        self._timers[target] = loop.call_later(REPEAT_WINDOW_S, lambda: asyncio.ensure_future(self._flush(target)))

    async def _flush(self, target: str) -> None:
        self._timers.pop(target, None)
        count = self._count.pop(target, 0)
        if count:
            await self._fire(f"{target}:{count}")
