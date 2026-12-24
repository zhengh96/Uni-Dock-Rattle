"""BFGSSTEP01. Replay scalar quadratics on the retained native line-trial probe."""
from fractions import Fraction as Q

from bench.bfgs_probe import ScalarPanel, _rn, _word


PLAN = "5c0501d87507ae218e31b5530bbcc86122de52b69d0a6105ba9de4b878dfd33a"
# Curvature, stationary point, and all expected visits in evaluation order.
PANEL = {
    "half": (Q(1, 2), 0, (4, 2, 0)),
    "shifted": (Q(1, 4), 2, (-2, -1, 2)),
    "third": (Q(3), 0, (1, -2, Q(-1, 2), 0)),
    "fifth": (Q(5), 0, (1, -4, Q(-3, 2), Q(-1, 4), Q(1, 1 << 53))),
    "negative": (Q(-1, 2), 0, (2, 3, Q(9, 2))),
}


def _point(name, x):
    a, c, _ = PANEL[name]
    return a * (x - c)**2 / 2, a * (x - c)


def second(name, mode="intact"):
    """First candidate on line two for the fixed, well-separated curvature cases."""
    if mode not in ("intact", "identity", "unscaled", "scale-only"):
        raise ValueError("unknown intervention")
    _, _, visits = PANEL[name]
    start, x = visits[0], visits[-2]
    g0 = _point(name, start)[1]
    g1 = _point(name, x)[1]
    s, y = _rn(x - start), _rn(g1 - g0)
    sy, yy = _rn(s * y), _rn(y * y)
    h = Q(1)
    # The scalar ratio sy / sqrt(ss*yy) is exactly +1 or -1 here.
    if sy > 0 and mode != "identity":
        if mode != "unscaled":
            h = _rn(sy / yy)
        if mode != "scale-only":
            hy, rho = _rn(h * y), _rn(1 / sy)
            factor = _rn(rho * _rn(1 + _rn(rho * _rn(y * hy))))
            left = _rn(h + _rn(_rn(factor * s) * s))
            right = _rn(rho * _rn(_rn(s * hy) + _rn(s * hy)))
            h = _rn(left - right)
    return float(_rn(x - _rn(h * g1)))


def request(name):
    _, _, visits = PANEL[name]
    words = [_word(visits[0]), 2, len(visits)]
    for x in visits:
        energy, derivative = _point(name, x)
        words.extend((1, _word(energy), _word(derivative)))
    return (" ".join(map(str, words)) + "\n").encode("ascii")


def expected(name):
    _, _, visits = PANEL[name]
    if _word(second(name)) != _word(visits[-1]):
        raise ValueError(f"{name}: update disagrees with fixed visit")
    x = visits[-1]
    energy, g = _point(name, x)
    reason = "gradient" if g == 0 else "iterations"
    rows = [f"visit {_word(v)}" for v in visits]
    rows.append(f"end {_word(x)} {_word(energy)} {_word(abs(g))} 2 {len(visits)} {reason}")
    return ("\n".join(rows) + "\n").encode("ascii")


_panel = ScalarPanel("BFGSSTEP01", PLAN, tuple(PANEL), request, expected)
capture = _panel.capture
review = _panel.review
verify = _panel.verify


if __name__ == "__main__":
    _panel.main(__doc__)
