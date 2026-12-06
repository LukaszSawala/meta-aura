from aura_yahboom_bringup.cmd_vel_timeout import Watchdog


def drain(w, now):
    return sum(w.should_send_zero(now) for _ in range(10))


def test_no_command_no_zero():
    assert drain(Watchdog(0.5), 10.0) == 0


def test_motion_then_silence_sends_repeated_zero():
    w = Watchdog(0.5)
    w.on_command(1.0, zero=False)
    assert drain(w, 1.4) == 0
    assert drain(w, 1.6) == Watchdog.ZERO_REPEATS
    assert drain(w, 5.0) == 0  # once per silence, not forever


def test_steady_commands_keep_driving():
    w = Watchdog(0.5)
    for i in range(20):
        w.on_command(1.0 + 0.1 * i, zero=False)
        assert not w.should_send_zero(1.0 + 0.1 * i + 0.05)


def test_own_zero_echo_does_not_cancel_repeats():
    w = Watchdog(0.5)
    w.on_command(1.0, zero=False)
    assert w.should_send_zero(2.0)
    w.on_command(2.01, zero=True)  # our zero arrives back
    assert drain(w, 2.05) == Watchdog.ZERO_REPEATS - 1


def test_explicit_stop_needs_no_zero():
    w = Watchdog(0.5)
    w.on_command(1.0, zero=False)
    w.on_command(1.2, zero=True)
    assert drain(w, 3.0) == 0
