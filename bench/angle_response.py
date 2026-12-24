"""Isolate angle weighting by toggling it on the same uncapped SEARCH contact."""
from decimal import Decimal as D, localcontext
import math

from bench.cartesian_enumeration import Case, run_probe
from ud2.dms import Atom, Molecule


def _difference(x, acceptor):
    donor, hydrogen = x[:3], x[3:]

    def minus(a, b):
        return tuple(i-j for i, j in zip(a, b, strict=True))

    def dot(a, b):
        return sum(i*j for i, j in zip(a, b, strict=True))

    def norm(a):
        return dot(a, a).sqrt()

    u, v = minus(donor, hydrogen), minus(acceptor, hydrogen)
    cosine = dot(u, v) / (norm(u) * norm(v))
    direction = max(D(0), min(D(1), cosine / D(-.76604444)))
    gap = norm(minus(donor, acceptor)) - D(1.8) - D(1.7)
    radial = max(D(0), min(D(1), gap / D(-.7)))
    return D(-.767) * radial * (direction - 1)


def reference(distance, hydrogen):
    """On-minus-off energy and six Cartesian derivatives for this fixture family."""
    with localcontext() as ctx:
        ctx.prec = 90
        x = list(map(D, (0, 0, 0, *hydrogen)))
        acceptor = (D(distance), D(0), D(0))
        if distance >= 3.5:
            # Equality selects the flat branch. Do not difference across a knot.
            return (0.,) * 7
        h = D("1e-32")
        values = [_difference(x, acceptor)]
        for i in range(6):
            left, right = x.copy(), x.copy()
            left[i] -= h
            right[i] += h
            values.append((_difference(right, acceptor) - _difference(left, acceptor)) / (2*h))
        return tuple(map(float, values))


def compare(actual, expected):
    for index, (a, b) in enumerate(zip(actual, expected, strict=True)):
        if not math.isclose(a, b, abs_tol=5e-14, rel_tol=5e-14):
            raise ValueError(f"angular response field {index} has {a}, expected {b}")


def check(program):
    pocket = {f"{field}_{axis}": size for axis in "xyz" for field, size in (("center", 0), ("size", 8))}
    donor = Atom(7, (0., 0., 0.), 0., 5)
    cases = [(3.375, p) for p in ((1., 0., 0.), (-1., 0., 0.), (1., 1., 0.), (1., 0., -1.))]
    cases.extend((r, (-1., 0., 0.)) for r in (math.nextafter(3.5, 0.), 3.5, math.nextafter(3.5, 4.)))
    records = []
    for distance, hydrogen in cases:
        a = Atom(8, (distance, 0., 0.), 0., 10)
        h = Atom(1, hydrogen, 0., 0)
        rec = Molecule(0, 0, 1, "acceptor", [a])
        lig = Molecule(0, 0, 2, "donor", [donor, h], [(0, 1, 1)])
        off, on = [run_probe(program, Case("angle", pocket, rec, lig, True, (True,), flag))
                   for flag in (False, True)]
        if max(on[0], off[0]) >= 0:
            raise ValueError("expected a single strictly negative uncapped contact")
        difference = tuple(x-y for x, y in zip(on, off, strict=True))
        expected = reference(distance, hydrogen)
        compare(difference, expected)
        records.append(dict(distance=distance, hydrogen=hydrogen, on=on, off=off, expected=expected))
    return records
