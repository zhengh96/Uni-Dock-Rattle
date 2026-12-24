"""Check the Cartesian D.z component on opposite sides of a signed angle cut."""
import argparse
from fractions import Fraction as Q
import json
import math
from pathlib import Path
import subprocess

from bench.cartesian_enumeration import Case, _atoms, _box, _line, check_report, check_rows
from bench.run import digest
from ud2.protocol import write_batch


D = 2.**-52
IMAGE = "c4538b9cff0084bcdde5fb847ca65675fd1318a7e310478f8d570298b51aa0f0"


def geometries():
    for s in (1, -1):
        for t in (0., D/2, 2*D, 2.**-20):
            yield D, s, t
        yield 0., s, 0.


def points(d, s, t):
    return ((0., 1.+d, float(s)), (0., 0., 0.), (1., 0., 0.), (1., -1., s*(-1.+t)))


def reference(d, s, t, kind):
    """Use projected rays on the yz plane. Evaluate the small offset directly."""
    a, _, _, p = points(d, s, t)
    u, v, w, z = map(Q, (a[1], a[2], p[1], p[2]))
    x, y = u*w + v*z, u*z - v*w
    dz = w / (w*w + z*z)
    if x >= -1 or abs(y) > Q(1, 1024) or kind not in (0, 1, 2):
        raise ValueError("outside the selected neighborhood")
    # Avoid subtracting nearly equal angles. The determinant sign is exact.
    offset = math.atan(float(abs(y)/-x))
    sign = (y > 0) - (y < 0)
    if kind == 2:
        energy, slope = (1 + math.cos(offset))/2, sign*math.sin(offset)/2
    else:
        scale = (2 + kind)/math.pi
        energy, slope = scale*offset, -sign*scale
    return x, y, dz, .5*energy, .5*slope*float(dz)


def rounded(d, s, t):
    """Reconstruct the binary64 operands of atan2 for this unit central axis."""
    a, _, _, p = points(d, s, t)
    return ((a[1]*p[1] + a[2]*p[2]).hex(), (a[1]*p[2] - a[2]*p[1]).hex())


def reversal(expected, actual):
    if not all(map(math.isfinite, (expected, actual))):
        raise ValueError("nonfinite field")
    return expected < 0 < actual or actual < 0 < expected


def classify(expected, actual, cut):
    reversed_sign = reversal(expected, actual)
    if abs(expected-actual) <= 1e-12:
        return "within"
    if cut:
        return "cut-nonzero"
    return "reversed" if reversed_sign else "shifted"


def observe(binary, dest, d, s, t, kind):
    x, y, dz, energy, field = reference(d, s, t, kind)
    mol = _atoms(*points(d, s, t))
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
    mol.penalties = [(0, 1, 2, 3, kind, 0., 1.)]
    case = Case(dest.name, _box(32.), _line(14.), mol, True, (True,)*4)
    dest.mkdir()
    with (dest/"request").open("x") as f:
        write_batch(f, case.pocket, case.receptor, [mol], angular=True)
    with (dest/"request").open("rb") as f, (dest/"stdout").open("xb") as out, (dest/"stderr").open("xb") as err:
        proc = subprocess.run([binary], stdin=f, stdout=out, stderr=err, timeout=60)
    (dest/"exit").write_text(str(proc.returncode)+"\n")
    proc.check_returncode()
    values = check_report(case, (dest/"stdout").read_text())
    check_rows(case, (dest/"stderr").read_text())
    if len(values) != 13 or not all(map(math.isfinite, values)):
        raise ValueError("expected energy and twelve finite gradient components")
    return dict(d=d, s=s, t=t, kind=kind, exact=[str(v) for v in (x, y, dz)],
                reconstructed=rounded(d, s, t), energy=energy, gradient=field,
                observed=values, energy_alarm=abs(values[0]-energy) > 1e-12,
                opposite_sign=reversal(field, values[12]),
                gradient_status=classify(field, values[12], y == 0 and kind != 2))


def panel(binary, folder):
    if digest(binary) != IMAGE:
        raise ValueError("unexpected native probe")
    folder.mkdir()
    rows = []
    for i, (d, s, t) in enumerate(geometries()):
        for kind in range(3):
            rows.append(observe(binary, folder/f"{i}-{kind}", d, s, t, kind))
    if digest(binary) != IMAGE:
        raise ValueError("native probe changed")
    return dict(image=IMAGE, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = panel(args.probe.resolve(strict=True), args.output)
    (args.output/"summary.json").write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
