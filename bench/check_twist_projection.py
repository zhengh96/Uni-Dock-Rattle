"""RR-16. Signed torsion derivative of a six-carbon RD3 ligand at a box wall."""
import argparse
from decimal import Decimal as D, localcontext
from itertools import combinations
import json
import math
from pathlib import Path
import subprocess

from bench.check_alignment import floating
from bench.check_contact_join import analytic


def fixture(excluded):
    # Every coordinate except y5 is inside the box at (alpha, beta) = (0, pi/2).
    pairs = list(combinations(range(6), 2)) if excluded else []
    return f"""RD3 -12 -12 -12 12 1.5 12 0
1 0 0 0 0
40 40 40 6 0 2 0 0
1
6 5 2 {len(pairs)} 0
0 1 -1 6 0 2 0 0
0 0 -1 6 0 2 0 0
0 0 0 6 0 2 0 0
1 0 0 6 0 2 0 0
1 0 1 6 0 2 0 0
0.5 2 1 6 0 2 0 0
0 1 1 2 2 3 3 4 4 5
0 1 2 3 -1.5707963267948966 4 2 3 4 5 0
5 4 3 2 -1.3258176636680326 4 0 1 2 3 0
{" ".join(f"{a} {b}" for a, b in pairs)}
0 0 0
"""


def reference(excluded):
    # At beta = pi/2 the wall gives (E, dE/dalpha) = (5, 5).
    # Pairs 04, 05, 15 have squared lengths 6-2sin(a), 6.25+cos(a)+2sin(a),
    # 5.25. Use those closed forms independently of trial and projection.
    if excluded:
        return 5., 5.
    with localcontext() as ctx:
        ctx.prec = 90
        energy = slope = D(5)
        for squared, half_rate in ((6, -1), (7.25, 1), (5.25, 0)):
            radius = D(squared).sqrt()
            gap = radius - 2*D(1.9)
            e, s, _ = analytic((gap, -.0534, -.0034, .840245, -.0265, 0., -.767, 1.,
                                True, False, False))
            cap = 10 / (10 + max(D(0), e/2))
            energy += e/2 * cap
            slope += s/2 * cap**2 * half_rate / radius
        return float(energy), float(slope)


def result(line, excluded):
    below, center, above, projected = map(floating, map(int, line.split()))
    slope = (above-below) * (2**17)
    if not all(math.isfinite(x) for x in (below, center, above, projected, slope)):
        raise ValueError("nonfinite projection")
    energy, derivative = reference(excluded)
    if abs(center-energy) > 1.e-12 or abs(slope-derivative) > 1.e-7:
        raise ValueError("energy or central difference disagrees with the six-carbon model")
    if abs(projected - slope) > 1.e-7:
        raise ValueError(f"projected {projected} disagrees with finite difference {slope}")
    return dict(energy=center, projected=projected, finite_difference=slope)


def validate(probe):
    rows = {}
    for name, excluded in (("wall", True), ("default", False)):
        p = subprocess.run([probe], input=fixture(excluded), text=True,
                           capture_output=True, timeout=15, check=True)
        rows[name] = result(p.stdout, excluded)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    print(json.dumps(validate(parser.parse_args().probe.resolve()), allow_nan=False))
