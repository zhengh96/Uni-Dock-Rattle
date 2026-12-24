"""A two-sided quaternion check independent of the polynomial pullback."""
import math
from pathlib import Path


def rotate_x(w):
    """Apply a unit quaternion to the first basis vector."""
    r = math.hypot(*w)
    if r == 0:
        return (1., 0., 0.)
    t = math.cos(r/2)
    x, y, z = (v*math.sin(r/2)/r for v in w)
    return (1-2*(y*y+z*z), 2*(x*y+t*z), 2*(x*z-t*y))


def slope(base, direction):
    # Centers (+/-1, +/-1, 0), unit amplitude and variance.
    def energy(t):
        x, y, z = rotate_x(tuple(a+t*b for a, b in zip(base, direction, strict=True)))
        return 2*math.exp(-((x-1)**2+(y-1)**2+z*z))
    h = 2.**-16
    return (energy(h)-energy(-h))/(2*h)


def test_full_turn_loses_only_the_transverse_part():
    z = (0., 0., 1.)
    rate = 4/math.e
    zero = (0.,)*3
    turns = [(math.tau, 0., 0.), (math.tau*.6, math.tau*.8, 0.)]
    for w in turns:
        assert math.dist(rotate_x(w), rotate_x(zero)) < 1e-14
        assert abs(slope(w, z)) < 1e-9
    assert abs(slope(zero, z) - rate) < 1e-9
    assert abs(slope(zero, (0., 0., -1.)) + rate) < 1e-9
    # The axial derivative survives. A zero map would satisfy only the first check.
    assert abs(slope((0., 0., math.tau), z) - rate) < 1e-9


def test_turn_stop_module_contains_pullback_and_derivative_obligations():
    proof = Path(__file__).resolve().parents[1] / "roundoff/src/TurnStop.antt"
    text = proof.read_text()
    for name in ("correspondence", "projection", "transverse", "witness", "reset_slope", "two_charts"):
        assert f"pub {name} :" in text
    for use in ("M.pullback", "sin_periodic", "cos_periodic", "DerivAt", "Velocity", "exp-pos", "G.along"):
        assert use in text
