"""Exact ordered contact lists over represented coordinates and RD3 topology.

The oracle makes a full scan of the statically retained receptor. It does not
use a spatial index, a floating point distance or a square root.
"""
import argparse
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from io import StringIO
import json
import math
from pathlib import Path
import struct
import subprocess

from bench.check_alignment import word
from ud2.dms import Atom, Molecule, Torsion, load
from ud2.protocol import write_batch


Pair = tuple[int, int]


@dataclass(frozen=True)
class Contacts:
    heavy: tuple[int, ...]
    pairs: tuple[Pair, ...]
    inter: tuple[Pair, ...]
    intra: tuple[Pair, ...]


@dataclass(frozen=True)
class Case:
    name: str
    pocket: dict
    receptor: Molecule
    ligand: Molecule
    grid: bool
    lookup: tuple[bool, ...]
    angular: bool = True


def _point(xyz):
    if len(xyz) != 3 or not all(math.isfinite(v) for v in xyz):
        raise ValueError("expected three finite coordinates")
    return tuple(Fraction(float(v)) for v in xyz)


def _hit(p, q):
    return sum((x-y)**2 for x, y in zip(p, q, strict=True)) < 64


def inside(p, q):
    return _hit(_point(p), _point(q))


def _short_paths(mol):
    adjacency = [set() for _ in mol.atoms]
    for i, j, _ in mol.bonds:
        adjacency[i].add(j)
        adjacency[j].add(i)
    for start in range(mol.size):
        visited = {start}
        queue = deque([(start, 0)])
        while queue:
            i, depth = queue.popleft()
            if depth == 3:
                continue
            for j in adjacency[i] - visited:
                visited.add(j)
                queue.append((j, depth + 1))
                if j > start:
                    yield start, j


def internal_pairs(mol):
    """Validated local atom IDs. Union the cuts of the non-axis heavy sites."""
    heavy = {i for i, atom in enumerate(mol.atoms) if atom.kind}
    separated = set()
    for rotor in mol.torsions.values():
        free = heavy.difference(rotor.atoms[1:3])
        moving = free.intersection(rotor.mobile)
        fixed = free - moving
        separated.update((min(i, j), max(i, j)) for i in moving for j in fixed)
    excluded = ({(min(i, j), max(i, j)) for i, j in mol.exclusions}
                if mol.exclusions else set(_short_paths(mol)))
    return tuple(sorted(separated - excluded))


def exact_contacts(pocket, receptor, ligand):
    """Compute the two Cartesian loop sequences for one supplied conformation."""
    bounds = []
    for axis in "xyz":
        c = pocket["center_" + axis]
        h = pocket["size_" + axis] / 2.0
        lo, hi = c - h, c + h
        if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
            raise ValueError("invalid pocket")
        bounds.append((lo - 8., hi + 8.))
    for mol in (receptor, ligand):
        if not mol.size or mol.size != len(mol.atoms):
            raise ValueError("inconsistent molecule")
    rec = tuple(_point(a.xyz) for a in receptor.atoms)
    lig = tuple(_point(a.xyz) for a in ligand.atoms)
    heavy = tuple(j for j, atom in enumerate(receptor.atoms) if atom.kind and
                  all(lo <= v <= hi for (lo, hi), v in zip(bounds, rec[j], strict=True)))
    pairs = internal_pairs(ligand)
    inter = tuple((i, j) for i, atom in enumerate(ligand.atoms) if atom.kind
                  for j in heavy if _hit(lig[i], rec[j]))
    intra = tuple((i, j) for i, j in pairs if _hit(lig[i], lig[j]))
    return Contacts(heavy, pairs, inter, intra)


def check_report(case, text):
    """Require ordered equality, including multiplicities, and decode finite output."""
    oracle = exact_contacts(case.pocket, case.receptor, case.ligand)
    if len(case.lookup) != sum(bool(a.kind) for a in case.ligand.atoms):
        raise ValueError("incorrect expected query count")
    if not case.grid and any(case.lookup):
        raise ValueError("lookup requires a grid")
    rows = text.splitlines()
    if len(rows) != 8:
        raise ValueError("expected eight probe lines")
    expected = (
        ("grid", (int(case.grid),)),
        ("heavy", oracle.heavy),
        ("pairs", (v for pair in oracle.pairs for v in pair)),
        ("lookup", map(int, case.lookup)),
        ("inter", (v for pair in oracle.inter for v in pair)),
        ("intra", (v for pair in oracle.intra for v in pair)),
        ("equal", ()),
    )
    for (key, values), row in zip(expected, rows[:7], strict=True):
        if row != " ".join([key, *map(str, values)]):
            raise ValueError(f"{case.name}: {key} mismatch")
    key, *words = rows[7].split(" ")
    if key != "values" or len(words) != 1 + 3 * case.ligand.size:
        raise ValueError("wrong Cartesian output shape")
    result = []
    for word in words:
        if not 1 <= len(word) <= 20 or not word.isascii() or not word.isdecimal():
            raise ValueError("expected a decimal u64")
        bits = int(word)
        if str(bits) != word or bits >= 1 << 64:
            raise ValueError("noncanonical u64")
        value = struct.unpack(">d", bits.to_bytes(8, "big"))[0]
        if not math.isfinite(value):
            raise ValueError("nonfinite Cartesian output")
        result.append(value)
    return tuple(result)


def check_rows(case, text):
    """Validate the separate row stream before accepting a live probe."""
    rows = text.splitlines()
    atoms = [(i, a) for i, a in enumerate(case.ligand.atoms) if a.kind]
    if (len(atoms) != len(case.lookup) or len(rows) != len(atoms) + 1
            or rows[0] != f"rows 1 {len(atoms)}"):
        raise ValueError(f"{case.name}: missing or malformed row trace")
    for (i, atom), indexed, row in zip(atoms, case.lookup, rows[1:], strict=True):
        total = 0.
        gradient = []
        for name, value in zip("xyz", atom.xyz, strict=True):
            center = case.pocket["center_" + name]
            half = case.pocket["size_" + name] / 2.
            x = float(value)
            # Clamp to the closest point on the closed box. Retain the
            # binary64 subtotal in axis order, then scale exactly once.
            delta = x - min(max(x, center - half), center + half)
            total += abs(delta)
            gradient.append(math.copysign(10., delta) if delta else 0.)
        wall = (10. * total, *gradient)
        expected = " ".join(["row", str(i), str(int(indexed)), *map(str, map(word, wall))])
        if row != expected or not all(map(math.isfinite, wall)):
            raise ValueError(f"{case.name}: wrong row at ligand site {i}, expected {expected!r}, got {row!r}")


def hydro_reference(case):
    """Neutral carbon fixtures and non-angular N-donor/O-acceptor mixtures."""
    from decimal import Decimal as D, localcontext
    atoms = case.ligand.atoms
    allowed = (0, 2) if case.angular else (0, 2, 5, 8, 10)
    if (case.ligand.penalties or any(a.kind not in allowed or a.charge
            for a in atoms + case.receptor.atoms)):
        raise ValueError("unsupported atom types, charges or torsional penalties")
    radii = {2: D(1.9), 5: D(1.8), 8: D(1.7), 10: D(1.7)}
    expected = exact_contacts(case.pocket, case.receptor, case.ligand)
    g = [[D(0)] * 3 for _ in atoms]
    with localcontext() as ctx:
        ctx.prec = 90
        energy = D(0)
        for i, atom in enumerate(atoms):
            if not atom.kind:
                continue
            for k, name in enumerate("xyz"):
                c = case.pocket["center_"+name]
                h = case.pocket["size_"+name] / 2
                a, b = D(c-h), D(c+h)
                v = D(float(atom.xyz[k]))
                if v < a or v > b:
                    energy += 10 * max(a-v, v-b)
                    g[i][k] += 10 if v > b else -10
        for internal, pairs in ((False, expected.inter), (True, expected.intra)):
            for i, j in pairs:
                right = atoms[j] if internal else case.receptor.atoms[j]
                dxyz = [D(float(u)) - D(float(v)) for u, v in
                        zip(atoms[i].xyz, right.xyz, strict=True)]
                radius = sum(v*v for v in dxyz).sqrt()
                left_kind, right_kind = atoms[i].kind, right.kind
                d = radius - (radii[left_kind] + radii[right_kind])
                first = D(-0.0534)*(-4*d*d).exp()
                second = D(-0.0034)*(-((d-3)**2)/4).exp()
                rep = D(0.840245)*min(d, D(0))
                hydro = D(-0.0265) if left_kind == right_kind == 2 else D(0)
                bond = D(-0.767) if {left_kind, right_kind} == {5, 10} else D(0)
                width = D(0.7)
                scale = D(1)/2 if internal else D(1)
                e = scale*(first + second + rep*d + hydro*max(0, min(1, D("1.5")-d))
                           + bond*max(0, min(1, -d/width)))
                slope = scale*(-8*d*first - (d-3)*second/2 + 2*rep -
                               (hydro if D("0.5") < d < D("1.5") else 0) -
                               (bond/width if -width < d < 0 else 0))
                cap = 10/(10+e) if e > 0 else D(1)
                energy += cap*e
                if radius:
                    for k, value in enumerate(dxyz):
                        force = cap*cap*slope*value/radius
                        g[i][k] += force
                        if internal:
                            g[j][k] -= force
        return tuple(map(float, (energy, *(v for row in g for v in row))))


def check_values(case, values):
    for index, (actual, wanted) in enumerate(zip(values, hydro_reference(case), strict=True)):
        if not math.isclose(actual, wanted, rel_tol=5e-14, abs_tol=5e-14):
            raise ValueError(f"{case.name}: Cartesian field {index} {actual} expected {wanted}")


def run_probe(path, case):
    packet = StringIO()
    write_batch(packet, case.pocket, case.receptor, [case.ligand], angular=case.angular)
    try:
        proc = subprocess.run([str(Path(path).resolve(strict=True))], input=packet.getvalue(),
                              text=True, capture_output=True, check=True, timeout=60)
    except subprocess.CalledProcessError as error:
        error.add_note(f"{case.name}: {error.stderr[-1000:]}")
        raise
    values = check_report(case, proc.stdout)
    check_rows(case, proc.stderr)
    return values


def _box(size):
    return {**{"center_" + a: 0. for a in "xyz"}, **{"size_" + a: size for a in "xyz"}}


def _atoms(*points, hydrogens=()):
    atoms = [Atom(1 if i in hydrogens else 6, p, 0., 0 if i in hydrogens else 2)
             for i, p in enumerate(points)]
    return Molecule(0, 0, len(atoms), "synthetic", atoms=atoms)


def _line(*xs, hydrogens=()):
    return _atoms(*((float(x), 0., 0.) for x in xs), hydrogens=hydrogens)


def fixtures():
    box = _box(32.)
    yield Case("gaussian", box, _line(0), _line(6), True, (True,))
    yield Case("oblique", box, _line(0), _atoms((1., -1.5, 2.)), True, (True,))
    yield Case("binary32-cell-skip", box, _line(-24, 8-2**-19),
               _line(-3*2**-21), True, (True,))
    eps = 2**-53
    yield Case("dyadic-shell", box, _line(0, eps, -eps, math.ulp(0.), eps, 8, hydrogens=(5,)),
               _line(8), True, (True,))
    z = math.nextafter(2**-51, 0.)
    yield Case("rounded-false-positive", box, _atoms((-z, -z, 0.)),
               _atoms((4., math.sqrt(48.), 0.)), True, (True,))
    chain = _line(eps, 2, 4, 6, 8)
    chain.bonds = [(i, i+1, 1) for i in range(4)]
    chain.roots = [0, 1]
    chain.torsions = {0: Torsion((0, 1, 2, 3), 0., (2, 3, 4))}
    yield Case("intra-shell", box, _line(-16), chain, True, (True,) * 5)
    # Only the two ends interact. The repulsive term is zero in intra-shell.
    clash = _atoms((0., 0., 0.), (1.5, 0., 0.), (2., -1., 1.),
                   (1., -2.1, .6), (1., -1.5, 2.))
    clash.bonds = [(i, i+1, 1) for i in range(4)]
    clash.roots = [0, 1]
    clash.torsions = {0: Torsion((0, 1, 2, 3), 0., (2, 3, 4))}
    yield Case("intra-clash", box, _line(-16), clash, True, (True,) * 5)
    yield Case("cropped", _box(2.), _line(9, 9.5), _line(2, -2), True, (True, True))
    yield Case("query-fallback", box, _line(-24, -17, 24), _line(-25, 17),
               True, (False, True))
    yield Case("shape-fallback", _box(5000.), _line(0, 1, 2), _line(8),
               False, (False,))
    for name in ("nested", "explicit", "hydrogen"):
        mol = _line(0, 1, 2, 3, 4, 5, 8, hydrogens=(6,) if name == "hydrogen" else ())
        if name == "nested":
            mol.atoms[5].xyz = (5., 0.5, -0.75)
        mol.bonds = [(i, i+1, 1) for i in range(6)]
        mol.roots = [0, 1, 2]
        mol.torsions = {
            0: Torsion((1, 2, 3, 4), 0., (3, 4, 5, 6)),
            1: Torsion((2, 3, 4, 5), 0., (4, 5, 6)),
        }
        if name == "explicit":
            mol.exclusions = {(0, 4)}
        yield Case(name, box, _line(-7, 13), mol, True,
                   (True,) * (6 if name == "hydrogen" else 7))
    # The first active site has index one. Endpoint scaling disables the grid.
    wide = dict(_box(2.), center_x=-4095.5, size_x=8193.)
    yield Case("masked-wall", wide, _line(2, hydrogens=(0,)),
               _line(2, 2, hydrogens=(0,)), False, (False,), False)
    yield Case("empty-rows", _box(8.), _line(11), _line(-3, 9, -2, hydrogens=(1,)),
               True, (True, True))
    for name, oxygen in (("mixed-roles", 10), ("mixed-no-acceptor", 8)):
        receptor = _line(2, -3)
        ligand = _line(0, 7)
        receptor.atoms[1] = Atom(8, (-3., 0., 0.), 0., oxygen)
        ligand.atoms[0] = Atom(7, (0., 0., 0.), 0., 5)
        yield Case(name, _box(8.), receptor, ligand, True, (True, True), angular=False)


def grid_guard_cases():
    """Additional indexed queries, separate from the historical probe panel."""
    translated = {**_box(2.), **{"center_" + a: 20000. for a in "xyz"}}
    yield Case("translated-grid", translated, _atoms((20000.75, 20000., 20000.)),
               _atoms((19999.25, 20000., 20000.)), True, (True,))

    # This centre recovers both RD3 x endpoints exactly. Averaging the
    # endpoints instead moves the upper face from 9.001071499999625 Å.
    pocket = dict(center_x=-1063.4994642500003, size_x=2145.0010715,
                  center_y=10., size_y=4., center_z=10., size_z=4.)
    yield Case("rr12-margin", pocket, _atoms((8.001071499999625, 10.00000651, 10.00000551)),
               _atoms((0.00107150000008005, 10.00000449, 10.00000449)), True, (True,))


def check(program, systems=(), *, grid_guards=False):
    if grid_guards and systems:
        raise ValueError("grid guard cases require a separate run")
    synthetic = list(grid_guard_cases() if grid_guards else fixtures())
    cases = synthetic.copy()
    for directory in systems:
        pocket = json.loads((directory / "grid.json").read_text())
        receptor, = load(directory / "receptor.dms", receptor=True)
        for ligand in load(directory / "ligand.dms"):
            cases.append(Case(f"{directory.name}/{ligand.key}", pocket, receptor, ligand,
                              True, (True,) * sum(bool(a.kind) for a in ligand.atoms)))
    results = []
    for i, case in enumerate(cases):
        values = run_probe(program, case)
        if i < len(synthetic):
            check_values(case, values)
        results.append(dict(case=case.name, energy=values[0], components=len(values) - 1))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    panel = parser.add_mutually_exclusive_group()
    panel.add_argument("--system", type=Path, action="append", default=[],
                       help="DMS directory, require an indexed lookup at every heavy atom")
    panel.add_argument("--grid-guards", action="store_true",
                       help="run only the translated grid and joint padding counterexamples")
    args = parser.parse_args()
    for row in check(args.probe, args.system, grid_guards=args.grid_guards):
        print(json.dumps(row, allow_nan=False))


if __name__ == "__main__":
    main()
