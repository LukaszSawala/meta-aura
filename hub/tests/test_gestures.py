import asyncio

from aura_hub import gestures
from aura_hub.gestures import PressCounter, classify


def test_raw_events_map_to_the_catalog():
    assert classify("capture:shortPress", "captureButton") == ("button", 1)
    assert classify("capture:doublePress", "captureButton") == ("button", 2)
    assert classify("capture:hold", "captureButton") == "button:hold"
    assert classify("select", "captouch") == ("touch", 1)
    assert classify("capture:hold", "captouch") == "touch:hold"
    assert classify("nav:up", "captouch") == "swipe:up"
    assert classify("drag:changed", "captouch") is None
    assert classify("button:action", "actionButton") == "button:action"  # unknown: bindable as is


async def run(presses, bindings, gap=0.05):
    fired = []

    async def fire(key):
        fired.append(key)

    counter = PressCounter(fire, lambda: bindings)
    for target, n in presses:
        await counter.press(target, n)
        await asyncio.sleep(gap)
    await asyncio.sleep(gestures.REPEAT_WINDOW_S + 0.1)
    return fired


async def test_single_press_fires_at_once_without_multi_bindings():
    fired = []

    async def fire(key):
        fired.append(key)

    await PressCounter(fire, lambda: {"touch:1": "photo"}).press("touch", 1)
    assert fired == ["touch:1"]  # no wait: nothing is bound to touch:2 or touch:3


async def test_repeats_add_up_when_a_higher_count_is_bound():
    assert await run([("touch", 1), ("touch", 1), ("touch", 1)], {"touch:3": "photo"}) == ["touch:3"]
    assert await run([("touch", 1), ("touch", 1)], {"touch:3": "photo"}) == ["touch:2"]
    # The glasses' own double press plus one more click is a triple.
    assert await run([("button", 2), ("button", 1)], {"button:3": "photo"}) == ["button:3"]


async def test_old_raw_binding_keys_are_renamed():
    assert gestures.migrate({"capture:shortPress": "photo", "select": "recenter"}) == {"button:1": "photo", "touch:1": "recenter"}
