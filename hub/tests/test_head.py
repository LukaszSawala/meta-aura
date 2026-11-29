import math

from aura_hub.head import AXES, PROMPTS, HeadTracker, axis, migrate, pose


def test_level_reading_from_testbed_l():
    p = pose([-9.7, -0.3, -0.8])  # looking level, 2026-11-29
    assert abs(p["pitch"]) < 6 and abs(p["roll"]) < 3 and p["heading"] is None


def test_looking_up_is_positive_pitch():
    # Testbed L, 2026-11-29: up is +accel; looking up tilts forward (+Z) toward the sky.
    assert pose([-6.9, 0.0, 6.9])["pitch"] > 40


def test_heading_quarter_turn():
    north = pose([-9.8, 0, 0], mag=[0, 0, 30])["heading"]  # field along forward: facing north
    east = pose([-9.8, 0, 0], mag=[0, 30, 0])["heading"]
    assert abs(north) < 1 or abs(north - 360) < 1
    assert abs(abs(east - 180) - 90) < 1  # 90 or 270 depending on Y's sign; checked on glasses later


def sample(pitch_deg: float, yaw_rate: float = 0.0, t: float = 0.0) -> dict:
    """Glasses-frame sample: head pitched by pitch_deg, turning at yaw_rate rad/s."""
    p = math.radians(pitch_deg)
    up = (-math.cos(p), 0.0, math.sin(p))
    return {"accel": [9.8 * up[0], 0.0, 9.8 * up[2]], "gyro": [yaw_rate * up[0], 0.0, yaw_rate * up[2]], "t_ms": t * 1000}


class Head:
    """Drives a tracker through poses with a simulated clock (15 samples per second)."""

    def __init__(self):
        self.tracker, self.t, self.pitch = HeadTracker(), 0.0, 0.0

    def hold(self, pitch: float, seconds: float = 0.6):
        out = None
        for _ in range(int(seconds * 15)):
            self.t += 1 / 15
            out = self.tracker.update(sample(pitch, 0.0, self.t), self.t)
        return out

    def turn(self, degrees: float, pitch: float = 0.0):
        rate = math.radians(degrees)  # over one second
        for _ in range(15):
            self.t += 1 / 15
            self.tracker.update(sample(pitch, rate, self.t), self.t)
        return self.hold(pitch)

    def confirm(self):
        return self.tracker.confirm(self.t, "test")


def test_gyro_yaw_integrates_degrees():
    head = Head()
    head.hold(0)
    assert abs(head.turn(30)["yaw"] - 30) < 3


def test_full_calibration_gives_percentages():
    head = Head()
    head.tracker.start()
    head.hold(4)  # "straight" is 4 deg up for this wearer
    assert head.confirm() == (False, PROMPTS["up"])
    head.hold(34)
    head.confirm()
    head.hold(-26)
    head.confirm()
    head.turn(-40)
    head.confirm()
    head.turn(80)  # from -40 to +40
    assert head.confirm() == (True, "Calibration done.")
    assert head.tracker.calibrated and not head.tracker.summary()["active"]

    out = head.turn(-20, pitch=19)  # yaw +20, pitch 15 above the 4 deg center
    assert out["rel"]["pitch"] == 15.0
    assert abs(out["control"]["x"] - 50) <= 4 and abs(out["control"]["y"] - 50) <= 1
    assert head.hold(-60)["control"]["y"] == -100  # beyond full down clamps


def test_too_small_a_swing_repeats_the_step():
    head = Head()
    head.tracker.start()
    head.hold(0)
    head.confirm()
    head.hold(3)
    finished, message = head.confirm()
    assert not finished and "only 3 degrees" in message and head.tracker.summary()["step"] == "up"


def test_recenter_keeps_ranges_and_cancel_restores():
    head = Head()
    head.tracker.calibration = {"center_pitch": 0.0, "center_roll": 0.0, "up": 30, "down": -30, "left": -40, "right": 40}
    head.hold(10)
    assert head.tracker.recenter(head.t) == (True, "Centered.")
    assert head.hold(10)["control"]["y"] == 0 and head.tracker.calibration["up"] == 30
    head.tracker.start()
    head.hold(-20)
    head.confirm()  # new center at -20
    head.tracker.cancel()
    assert head.tracker.calibration["center_pitch"] == 10.0


def test_axis_signs_follow_the_calibration():
    assert axis(20, 40, -40) == 0.5 and axis(-20, 40, -40) == -0.5
    assert axis(20, -40, 40) == -0.5  # a mirrored sensor still maps the "right" pose to +100%
    assert axis(90, 40, -40) == 1.0


def test_pose_on_the_wrong_side_is_named():
    head = Head()
    head.tracker.start()
    head.hold(0)
    head.confirm()
    head.hold(30)
    head.confirm()
    head.hold(20)  # "down" but above center
    assert head.confirm() == (False, "That was on the up side. " + PROMPTS["down"])


def test_version_1_calibration_is_migrated():
    # Testbed L's real calibration under the old sign: full up read -45 deg.
    old = {"center_pitch": 22.32, "center_roll": 5.31, "up": -44.79, "down": 41.97, "left": -58.94, "right": 61.23}
    new = migrate(old)
    assert new["up"] == 44.79 and new["down"] == -41.97 and new["right"] == -61.23 and new["axes"] == AXES
    assert migrate(new) == new


def test_gyro_only_samples_still_turn_yaw():
    head = Head()
    head.hold(0)
    rate = math.radians(30)
    for _ in range(15):
        head.t += 1 / 15
        head.tracker.update({"gyro": [-rate, 0.0, 0.0], "t_ms": head.t * 1000}, head.t)  # up is -X when level
    assert abs(head.hold(0)["yaw"] - 30) < 3
