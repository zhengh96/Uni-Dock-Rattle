"""Isolate the hydrophobic energy and gradient at two knots and a smooth point."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
import os
from pathlib import Path

from bench.cartesian_enumeration import Case, run_probe
from ud2.dms import Atom, Molecule


# The two carbon kinds have the same radius. Use the actual binary64 inputs.
CONTACT = 2 * Q(1.9)
STEP = Q(7, 1024)
W = Q(.0265)
# Radius, direction (norm 7), ideal left and right radial slopes.
POINTS = {
    "lower": (CONTACT + Q(1, 2), (7, 0, 0), 0, W),
    "oblique": (Q(77, 16), (2, -3, 6), W, W),
    "upper": (CONTACT + Q(3, 2), (7, 0, 0), W, 0),
}


def verify(folder, pin):
    inventory_path = folder / "hashes.json"
    if inventory_path.is_symlink() or not inventory_path.is_file():
        raise ValueError("expected a regular inventory file")
    raw = inventory_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("unexpected native artifact inventory")
    inventory = json.loads(raw)
    digest = inventory.get("enum_probe/enum_probe.verdict")
    for name in ("enum_probe", "enum_probe.verdict"):
        path = folder / name
        if (path.is_symlink() or not path.is_file() or digest != inventory.get("enum_probe/" + name)
                or digest != hashlib.sha256(path.read_bytes()).hexdigest()):
            raise ValueError(f"unexpected native artifact {name}")
    if not os.access(folder / "enum_probe", os.X_OK):
        raise ValueError("the native probe is not executable")
    return digest


def cases(name, step):
    radius, axis, _, _ = POINTS[name]
    xyz = tuple(float((radius + step * STEP) * k / 7) for k in axis)
    box = {f"{field}_{a}": v for field, v in (("center", 0.), ("size", 16.)) for a in "xyz"}
    ligand = Molecule(0, 0, 1, "L", [Atom(6, xyz, 0., 2)])
    for kind in (2, 3):
        receptor = Molecule(0, 0, 1, "R", [Atom(6, (0., 0., 0.), 0., kind)])
        yield Case(f"{name}/{step}/{kind}", box, receptor, ligand, True, (True,))


def evaluate(name, rows):
    radius, axis, left, right = POINTS[name]
    for step, row in zip((-1, 0, 1), rows, strict=True):
        gap = radius + step * STEP - CONTACT
        energy = -W * max(0, min(1, Q(3, 2) - gap))
        slope = W if Q(1, 2) < gap < Q(3, 2) else 0
        expected = (energy, *(slope * k / 7 for k in axis))
        for field, actual, target in zip(("energy", "x", "y", "z"), row, expected, strict=True):
            if not math.isclose(actual, float(target), abs_tol=5e-14, rel_tol=0):
                raise ValueError(f"{name}/{step}: incorrect hydrophobic {field} {actual}")
    lo, mid, hi = rows
    a = (mid[0] - lo[0]) / float(STEP)
    b = (hi[0] - mid[0]) / float(STEP)
    # Two endpoint errors of at most 5e-14 each, divided by 7/1024.
    if abs(a - float(left)) > 1.5e-11 or abs(b - float(right)) > 1.5e-11:
        raise ValueError(f"{name}: unexpected one-sided slope")
    return dict(left=a, right=b, centered=(a+b)/2,
                reported=math.fsum(g*k for g, k in zip(mid[1:], axis, strict=True))/7,
                differences=rows)


def run(folder, pin):
    binary = verify(folder, pin)
    results = {}
    for name in POINTS:
        rows = []
        for step in (-1, 0, 1):
            on, off = [run_probe(folder / "enum_probe", case) for case in cases(name, step)]
            if max(on[0], off[0]) >= 0:
                raise ValueError("expected two negative, uncapped pair energies")
            rows.append(tuple(a-b for a, b in zip(on, off, strict=True)))
        results[name] = evaluate(name, rows)
    verify(folder, pin)
    return dict(hashes_sha256=pin, enum_probe_sha256=binary, cases=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--hashes-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.hashes_sha256), indent=2, allow_nan=False))
