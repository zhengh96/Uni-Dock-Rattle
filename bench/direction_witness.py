"""Observe the selected smooth branch of a tied explicit donor on RD3 inputs."""
from decimal import Decimal as D, localcontext
from io import StringIO
import math

from bench.cartesian_enumeration import Case, run_probe
from ud2.dms import Atom, Molecule
from ud2.protocol import write_batch


def cases():
    """One active N donor pair per case. A planar NH2 also carries a carbon."""
    pocket = {f"{key}_{axis}": n for axis in "xyz" for key, n in (("center", 0), ("size", 8))}

    def site(x, sign, ys=(), kind=5, reverse=False):
        atoms = [Atom(8 if kind == 10 else 7, (x, 0., 0.), 0., kind)]
        atoms.extend(Atom(1, (x + sign*.75, y, 0.), 0., 0) for y in ys)
        indices = list(range(1, len(atoms)))
        if reverse:
            indices.reverse()
        if len(ys) == 2:
            # Planar antecedent keeps the explicit H branch in free_rotor.
            indices.append(len(atoms))
            atoms.append(Atom(6, (x - sign*1.375, 0., 0.), 0., 2))
        return Molecule(0, 0, len(atoms), "site", atoms, [(0, j, 1) for j in indices])

    r = 3.375
    for name, h in (("up", (.75, -.75)), ("down", (-.75, .75)), ("second", (1., -.75))):
        yield Case("ligand-"+name, pocket, site(r, -1, kind=10),
                   site(0., 1, h, reverse=True), True, (True, True))
    for name, reverse in (("up", False), ("down", True)):
        yield Case("receptor-"+name, pocket, site(r, -1, (.75, -.75), reverse=reverse),
                   site(0., 1, kind=10), True, (True,))
    for name, y, z in (("tie", .75, .75), ("forward", .75, 1.), ("reverse", 1., .75)):
        yield Case("role-"+name, pocket, site(r, -1, (z,), 7), site(0., 1, (y,), 7), True, (True,))


def _squared(a, b):
    return sum((x-y)**2 for x, y in zip(a, b, strict=True))


def _weight(x, y, donor):
    side, index = donor
    a, b = (x, y) if side == "ligand" else (y, x)
    # Cosine rule on the triangle, without constructing either unit ray.
    dh2, ah2 = _squared(a[0], a[index]), _squared(b[0], a[index])
    cosine = (dh2 + ah2 - _squared(a[0], b[0])) / (2*(dh2*ah2).sqrt())
    weight = cosine / D(-.76604444)
    if not 0 < weight < 1:
        raise ValueError("expected an interior direction ramp")
    return weight


def _energy(case, x, y, donor):
    # Fixed neutral fixtures only. No hydrophobic, torsional, bias or wall terms.
    radii = {2: D(1.9), 5: D(1.8), 7: D(1.8), 10: D(1.7)}
    total = D(0)
    for i, a in enumerate(case.ligand.atoms):
        for j, b in enumerate(case.receptor.atoms):
            if not a.kind or not b.kind:
                continue
            d = _squared(x[i], y[j]).sqrt() - radii[a.kind] - radii[b.kind]
            e = (D(-.0534)*(-4*d*d).exp() + D(-.0034)*(-((d-3)/2)**2).exp()
                 + D(.840245)*min(d, D(0))**2)
            if i == j == 0:
                if not D(-.7) < d < 0:
                    raise ValueError("expected an interior radial ramp")
                e += D(-.767) * (d / D(-.7)) * _weight(x, y, donor)
            if e >= 0:
                raise ValueError("expected uncapped negative contacts")
            total += e
    return total


def _branch(case, x, y, donor):
    # Holding the branch fixed is essential. Differencing max at a tie
    # would mix two distinct one-sided derivatives.
    def displaced(i, k, delta):
        row = list(x[i])
        row[k] += delta
        return _energy(case, x[:i] + [row] + x[i+1:], y, donor)

    values = [_energy(case, x, y, donor)]
    h = D("1e-32")
    for i in range(len(x)):
        for k in range(3):
            values.append((displaced(i, k, h) - displaced(i, k, -h)) / (2*h))
    return list(map(float, values))


def reference(case):
    """Differentiate the isolated winning role and every other exact maximizer."""
    with localcontext() as ctx:
        ctx.prec = 90
        x, y = ([[D(v) for v in a.xyz] for a in mol.atoms] for mol in (case.ligand, case.receptor))
        candidates = [("ligand", i) for i, a in enumerate(case.ligand.atoms) if not a.kind]
        candidates.extend(("receptor", j) for _, j, _ in case.receptor.bonds
                          if not case.receptor.atoms[j].kind)
        weights = {donor: _weight(x, y, donor) for donor in candidates}
        winner = max(weights, key=weights.get)
        others = {f"{side}:{i}": _branch(case, x, y, (side, i))
                  for (side, i), w in weights.items() if (side, i) != winner and w == weights[winner]}
        return dict(selected=f"{winner[0]}:{winner[1]}",
                    weights={f"{s}:{i}": float(w) for (s, i), w in weights.items()},
                    expected=_branch(case, x, y, winner), tied_alternatives=others)


def validate(case, values):
    row = reference(case)
    for i, (actual, expected) in enumerate(zip(values, row["expected"], strict=True)):
        if not math.isclose(actual, expected, abs_tol=5e-14, rel_tol=5e-14):
            field = "energy" if i == 0 else f"gradient[{(i-1)//3}][{(i-1)%3}]"
            raise ValueError(f"{case.name}: {field} {actual}, expected {expected}")
    return row


def check(program):
    records = []
    for case in cases():
        packet = StringIO()
        write_batch(packet, case.pocket, case.receptor, [case.ligand], angular=case.angular)
        actual = run_probe(program, case)
        records.append(dict(name=case.name, rd3=packet.getvalue(), actual=list(actual),
                            **validate(case, actual)))
    return records
