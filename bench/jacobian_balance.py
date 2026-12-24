"""Probe two explicit four-site Jacobians with exact dyadic x components."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path

from bench.cartesian_enumeration import Case, _atoms, _box, _line, run_probe
from bench.run import digest


def witness(exponent):
    if exponent not in (0, 24):
        raise ValueError("unreviewed lever arm")
    h = 2.**-exponent
    mol = _atoms((0., h, -2.**-53), (0., 0., 0.), (0., 0., 1.), (h/2, -h/2, 1.))
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
    # phi = -3 pi/4. Folding adds pi. The slope of the planar ramp is
    # pi/(pi/2) = 2, exactly cancelled by the search weight of 1/2.
    mol.penalties = [(0, 1, 2, 3, 0, 0., math.pi)]
    return Case(f"translation-{exponent}", _box(32.), _line(14.), mol, True, (True,) * 4)


def check_x(values, exponent):
    # u.v = 2^-53, w.v = 0. Both outer x values are 1/h. Only row B
    # rounds a midpoint. Check each site before checking the exact sum.
    outer = 2**exponent
    residual = Fraction(outer, 2**53)
    words = list(map(Fraction, values))
    if words != [outer, -outer, residual - outer, outer]:
        raise ValueError("unexpected four-site derivative")
    return sum(words)


def evaluate(binary):
    rows = []
    for k in (0, 24):
        fields = run_probe(binary, witness(k))
        if not math.isclose(fields[0], math.pi/4, abs_tol=1e-14, rel_tol=0.):
            raise ValueError("inactive or wrong strain branch")
        drift = check_x(fields[1::3], k)
        rows.append(dict(exponent=k, observed=fields, residual=str(drift)))
    return dict(binary=digest(binary), cases=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("enum_probe", type=Path)
    print(json.dumps(evaluate(parser.parse_args().enum_probe), allow_nan=False))
