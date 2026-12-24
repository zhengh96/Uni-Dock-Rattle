"""Closed forms for isolated cis, quarter-turn and mirrored RD3 poses."""
import argparse
import json
import math
from pathlib import Path
import sys

from bench.cartesian_enumeration import Case, _atoms, _box, _line, run_probe
from bench.run import digest


def reference(u, v, kind, share):
    """B=(0,0,0), C=(1,0,0), A=(0,1,0), D=(1,u,v). No other terms."""
    if (u, v) not in ((1, 0), (1, 1), (1, -1), (0, 1), (0, -1), (.25, 1)):
        raise ValueError("outside the analytic panel")
    q = u*u + v*v
    if kind == 0:
        if v == 0 or u == 0:
            value, slope = float(u == 0), 0.
        else:
            value = .5 if u == 1 else 2 * math.atan(4) / math.pi
            slope = math.copysign(2 / math.pi, v)
    elif kind == 1 and u != .25:
        if v == 0:
            value, slope = 1., 0.
        else:
            # At pi/4 the nearest well peak is zero, at pi/2 it is 2pi/3.
            value = .25 if u == 1 else .5
            slope = math.copysign(3 / math.pi, -v if u == 1 else v)
    elif kind == 2:
        value, slope = (1 - u / math.sqrt(q)) / 2, v / (2 * math.sqrt(q))
    else:
        raise ValueError("unsupported torsion profile")

    # The bond axis is x, both end vectors are normal to it. Rotating
    # either end changes the angle with opposite signs. Translation of
    # either axis endpoint cancels the displacement of its outer atom.
    f = (.5 * share) * slope
    y, z = f * v / q, f * u / q
    return ((.5 * share) * value, 0., 0., -f, 0., 0., f, 0., y, -z, 0., -y, z)


def check(want, seen):
    for i, (x, y) in enumerate(zip(want, seen, strict=True)):
        if not math.isfinite(y) or not math.isclose(x, y, abs_tol=2e-14, rel_tol=2e-14):
            raise ValueError(f"strain field {i}, expected {x}, got {y}")


def cases():
    for u, v in ((1, 0), (1, 1), (1, -1), (0, 1), (0, -1)):
        for kind in range(3):
            yield u, v, kind, .5
    yield .25, 1, 0, sys.float_info.max


def subtotal(binary):
    """One flat cis term and one nearly saturated linear ramp."""
    d = sys.float_info.epsilon
    b = 2.**1023
    mol = _atoms((0., 1., 0.), (0., 0., 0.), (1., 0., 0.), (1., 1., 0.), (1., 4*d, 1.))
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1), (2, 4, 1)]
    mol.penalties = [(0, 1, 2, 3, 1, 0., (1 - 7.5*d)*b),
                     (0, 1, 2, 4, 0, math.pi/2 - (1.25 + 4*d), (1 + 10*d)*b)]
    case = Case("strain-subtotal", _box(32.), _line(14.), mol, True, (True,) * 5)
    observed = run_probe(binary, case)
    # Nearest-even product, quotient, addition and final factor 1/2.
    expected = (1 - d)*b
    if observed[0] != expected:
        raise ValueError(f"rounded subtotal: expected {expected}, got {observed[0]}")
    return dict(case=case.name, observed=observed, expected_energy=expected)


def shared():
    """Two tilted ends around B-C, separated by a collinear, skipped end."""
    mol = _atoms((0., 1., 0.), (0., 0., 0.), (1., 0., 0.),
                 (1., 1., 1.), (1., 1., -1.), (2., 0., 0.))
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1), (2, 4, 1), (2, 5, 1)]
    mol.penalties = [(0, 1, 2, 3, 0, 0., .5),
                     (0, 1, 2, 5, 1, 0., 1.),
                     (0, 1, 2, 4, 2, 0., .75)]
    case = Case("strain-shared", _box(32.), _line(14.), mol, True, (True,) * 6)
    a = reference(1, 1, 0, .5)
    b = reference(1, -1, 2, .75)
    # The first ten words are energy and the three common sites.
    common = tuple(x+y for x, y in zip(a[:10], b[:10], strict=True))
    return case, (*common, *a[10:], *b[10:], 0., 0., 0.)


def order_case(swap):
    """The B_z forces are +2^53, +1 and -2^53 before any reordering."""
    mol = _atoms((0., 1., 0.), (0., 0., 0.), (1., 0., 0.),
                 (1., 0., 1.), (1., 0., 2.), (1., 0., -1.))
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1), (2, 4, 1), (2, 5, 1)]
    ends = (3, 5, 4) if swap else (3, 4, 5)
    mol.penalties = [(0, 1, 2, i, 2, 0., 4. if i == 4 else 2.**55) for i in ends]
    return Case(f"strain-order-{int(swap)}", _box(32.), _line(14.), mol, True, (True,) * 6)


def check_order(swap, observed):
    expected = 1. if swap else 0.
    if observed[6].hex() != expected.hex():
        raise ValueError(f"ordered B_z expected {expected.hex()}, got {observed[6].hex()}")


def borderline(arm, label):
    """Vary one squared norm around binary64(1e-16), leaving the others larger."""
    y, z = {
        "below": (3e-9, 4e-9),
        "tie-low": (math.nextafter(6e-9, 0.), 8e-9),
        "tie-high": (6e-9, 8e-9),
        "above": (12e-9, 16e-9),
    }[label]
    # The cosines are 4/5, -1 and 3/5 up to the perturbation of y.
    # The cosine profile at unit share and weight 1/2 gives (1-cos)/4.
    first, third, last, value = {
        "left": ((0., y, z), (1., 0., 0.), (1., 0., 1.), .05),
        "axis": ((3., 0., 0.), (0., y, z), (-3., y, z), .5),
        "right": ((0., 1., 0.), (1., 0., 0.), (1., y, z), .1),
    }[arm]
    mol = _atoms(first, (0., 0., 0.), third, last)
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
    mol.penalties = [(0, 1, 2, 3, 2, 0., 1.)]
    case = Case(f"frame-{arm}-{label}", _box(32.), _line(14.), mol, True, (True,) * 4)
    return case, 0. if label == "below" else value


def oriented_frame():
    """Nonparallel normals (1,-10,7) and (19,17,-5) around (-1,2,3)."""
    mol = _atoms((1., 2., 3.), (3., 5., 7.), (2., 7., 10.), (6., 4., 15.))
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
    mol.penalties = [(0, 1, 2, 3, 2, 0., 1.)]
    case = Case("frame-handedness", _box(32.), _line(14.), mol, True, (True,) * 4)
    # Dot product -186 and scalar triple product +69.
    denom = math.sqrt(150 * 675)
    factor = 69 * 14 / (4 * denom)
    first = tuple(-factor * i / 150 for i in (1, -10, 7))
    last = tuple(factor * i / 675 for i in (19, 17, -5))
    return case, (1 + 186 / denom) / 4, first, last


def frame_panel(binary):
    rows = []
    for arm in ("left", "axis", "right"):
        for label in ("below", "tie-low", "tie-high", "above"):
            case, expected = borderline(arm, label)
            observed = run_probe(binary, case)
            if expected == 0.:
                if any(x != 0. for x in observed):
                    raise ValueError(f"{case.name} should skip the penalty")
            else:
                check([expected], observed[:1])
            rows.append(dict(case=case.name, expected_energy=expected, observed=observed))
    case, energy, first, last = oriented_frame()
    observed = run_probe(binary, case)
    check([energy, *first, *last], [*observed[:4], *observed[10:]])
    rows.append(dict(case=case.name, expected_energy=energy, observed=observed,
                     expected_first=first, expected_last=last))
    return rows


def evaluate(binary):
    rows = []
    for u, v, kind, share in cases():
        mol = _atoms((0., 1., 0.), (0., 0., 0.), (1., 0., 0.), (1., u, v))
        mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
        mol.penalties = [(0, 1, 2, 3, kind, 0., share)]
        case = Case(f"strain-{u}-{v}-{kind}", _box(32.), _line(14.), mol, True, (True,) * 4)
        observed = run_probe(binary, case)
        expected = reference(u, v, kind, share)
        check(expected, observed)
        rows.append(dict(case=case.name, observed=observed, expected=expected))
    case, expected = shared()
    observed = run_probe(binary, case)
    check(expected, observed)
    order = []
    for swap in (False, True):
        trial = order_case(swap)
        fields = run_probe(binary, trial)
        check_order(swap, fields)
        order.append(dict(case=trial.name, observed=fields, expected_bz=float(swap)))
    return dict(binary=digest(binary), cases=rows, subtotal=subtotal(binary), order=order,
                frames=frame_panel(binary),
                shared=dict(case=case.name, expected=expected, observed=observed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("enum_probe", type=Path)
    print(json.dumps(evaluate(parser.parse_args().enum_probe), allow_nan=False))
