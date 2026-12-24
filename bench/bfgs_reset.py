"""BFGSRESET01. Unprojected scalar witnesses with a consistent rejected revisit."""
from fractions import Fraction as Q
from math import sqrt

from bench.bfgs_probe import ScalarPanel, _rn, _word


PLAN = "b0103e9424429ad12f18f1bd66d6927f594c60398044715da7ace7925def20d4"
NAMES = ("factor", "entry", "positive", "unit")


def _script(name):
    if name == "unit":
        return Q(-1), [(3, -1), (2, -Q(1, 2**55)), (1, 2), (0, 0)]
    b, d = Q(1, 2**80), 2**180
    gradient = {"factor": 2**90, "entry": 2**87 - 2**35, "positive": 2**86 - 2**35}[name]
    start = (4*d, b)
    return b, [start, (3*d, -1), start, (2*d, -(2**35)), (d, gradient), (0, 0)]


def _update(h, s, y, first):
    """Replay the accepted scalar secant, rounding each production operation."""
    sy, yy, ss = _rn(s*y), _rn(y*y), _rn(s*s)
    if sy <= 1.e-12 * sqrt(_rn(ss*yy)) or not yy:
        if first or sy >= 0:
            raise ValueError("unexpected curvature guard")
        return h, {}
    if first:
        h = _rn(sy/yy)
    hy, rho = _rn(h*y), _rn(1/sy)
    factor = _rn(rho * _rn(1 + _rn(rho * _rn(y*hy))))
    left = _rn(h + _rn(_rn(factor*s)*s))
    right = _rn(rho * _rn(_rn(s*hy) + _rn(s*hy)))
    return _rn(left-right), dict(s=s, y=y, rho=rho, hy=hy, factor=factor,
                                 prior=h, secant=s/y,
                                 exact_entry_on_factor=h + factor*s*s - 2*rho*s*hy)


def predict(name):
    """Fixed paths only. Compare real secant, old entry and actual descent fallback."""
    x, replies = _script(name)
    e, g = replies[0]
    visits, decisions, history = [x], [], []
    h, alpha = Q(1), Q(1)
    for i, (next_e, next_g) in enumerate(replies[1:], 1):
        direction = _rn(h*g)
        if _rn(g*direction) <= 0:
            if h != 0 or not g:
                raise ValueError("unexpected source of reset")
            direction = g
        trial = _rn(x - _rn(alpha*direction))
        visits.append(trial)
        s = _rn(trial-x)
        slope = _rn(s*g)
        if slope >= 0:
            raise ValueError("unevaluated trial")
        accepted = next_e < e and next_e <= _rn(e + _rn(Q(0.0001)*slope))
        decisions.append(accepted)
        if not accepted:
            if (trial, next_e, next_g) != (visits[0], *replies[0]):
                raise ValueError("inconsistent revisit")
            alpha /= 2
            continue
        y = _rn(Q(next_g)-g)
        x, e, g, alpha = trial, next_e, next_g, Q(1)
        if i < len(replies)-1:
            if not _rn(Q(g)*g):
                raise ValueError("premature gradient stop")
            h, row = _update(h, s, y, not history)
            history.append(h)
    if e != 0 or g != 0 or not row:
        raise ValueError("missing final update or zero-gradient endpoint")
    penultimate, gradient = visits[-2], replies[-2][1]
    return dict(**row, visits=visits, decisions=decisions, h=history,
                ideal_trial=penultimate - row["secant"]*gradient,
                kept_trial=_rn(penultimate - _rn(row["prior"]*gradient)))


def request(name):
    start, replies = _script(name)
    fields = [_word(start), 3 if name == "unit" else 4, len(replies)]
    for energy, g in replies:
        fields.extend((1, _word(energy), _word(g)))
    return (" ".join(map(str, fields)) + "\n").encode("ascii")


def expected(name):
    model = predict(name)
    positions = model["visits"]
    steps = sum(model["decisions"])
    text = "".join(f"visit {_word(x)}\n" for x in positions)
    text += f"end {_word(positions[-1])} 0 0 {steps} {len(positions)} gradient\n"
    return text.encode("ascii")


_panel = ScalarPanel("BFGSRESET01", PLAN, NAMES, request, expected)
capture = _panel.capture
review = _panel.review
verify = _panel.verify


if __name__ == "__main__":
    _panel.main(__doc__)
