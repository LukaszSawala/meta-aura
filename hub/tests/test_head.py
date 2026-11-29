from aura_hub.head import pose


def test_level_reading_from_testbed_l():
    p = pose([-9.7, -0.3, -0.8])  # looking level, 2026-11-29
    assert abs(p["pitch"]) < 6 and abs(p["roll"]) < 3 and p["heading"] is None


def test_looking_up_is_positive_pitch():
    assert pose([-6.9, 0.0, -6.9])["pitch"] > 40


def test_heading_quarter_turn():
    north = pose([-9.8, 0, 0], mag=[0, 0, 30])["heading"]  # field along forward: facing north
    east = pose([-9.8, 0, 0], mag=[0, 30, 0])["heading"]
    assert abs(north) < 1 or abs(north - 360) < 1
    assert abs(abs(east - 180) - 90) < 1  # 90 or 270 depending on Y's sign; checked on glasses later
