from plantsim.control import AUTO, MAN, PI, Valve


def _first_order(c, steps=600, dt=1.0, gain=2.0, tau=20.0, pv=0.0):
    for _ in range(steps):
        op = c.update(pv, dt)
        pv += dt / tau * (gain * op / 100 - pv)
    return pv


def test_pi_reaches_setpoint():
    c = PI("X", kc=20.0, ti=30.0, direct=False, sp=1.0, op=0.0)
    assert abs(_first_order(c) - 1.0) < 0.01


def test_output_clamped():
    c = PI("X", kc=50.0, ti=5.0, direct=False, sp=10.0, op=50.0)
    for _ in range(100):
        c.update(0.0, 1.0)
    assert c.op == 100.0
    for _ in range(100):
        c.update(20.0, 1.0)
    assert c.op == 0.0


def test_man_holds_and_transfer_is_bumpless():
    c = PI("X", kc=5.0, ti=10.0, direct=True, sp=0.0, op=40.0, mode=MAN)
    assert c.update(10.0, 1.0) == 40.0
    c.mode = AUTO
    op1 = c.update(10.0, 1.0)          # first AUTO scan: no proportional kick, only one integral step
    assert abs(op1 - 40.0) <= 5.0 * 1.0 / 10.0 * 10.0 + 1e-9


def test_bad_pv_holds_output():
    c = PI("X", kc=5.0, ti=10.0, direct=True, sp=0.0, op=40.0)
    assert c.update(float("nan"), 1.0) == 40.0


def test_valve_follows_demand_and_sticks():
    v = Valve(50.0)
    for _ in range(10):
        v.update(60.0, 10.0)
    assert abs(v.pos - 60.0) < 0.1
    v.stiction = 2.0
    v.update(61.0, 10.0)
    assert v.pos == 60.0 or abs(v.pos - 60.0) < 1e-9     # inside the deadband: stuck
    v.update(63.0, 10.0)
    assert v.pos > 61.5                                   # breaks free and jumps
