"""RINGTHRESH01. Exact area and binary64 branch decisions on one hexagon family."""
import argparse
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess

from bench.ring_geometry import Case, _area, _decode, bits, reference
from bench.ring_overlap import PROGRAM, rd3


SEARCH = "d0f2f41679948ec01efdef88f7de8c95022027f1cb811e28830da611e45ace6d"
T = 1e-6
R = math.nextafter(T, 0.)
GRID = range(0, 37, 6)


def cases():
    h = 2.**-11
    for k in GRID:
        u = (h, 0., 0.)
        v = (0., R/(6*h), -k*2.**-50/(6*h))
        w = (-h, v[1], v[2])
        first = (u, v, w)
        ring = first + tuple(tuple(-x for x in p) for p in first)
        yield Case((*ring, (1., 2., 3.)), tuple(range(6)))


def _exact(total, x):
    result = total+x
    if Q(result) != Q(total)+Q(x):
        raise ValueError("rounded center or area")
    return result


def _norm(case):
    p = [case.points[i] for i in case.ids]
    if len(set(p)) != 6:
        raise ValueError("duplicate site")
    for axis in zip(*p):
        total = 0.
        for x in axis:
            total = _exact(total, x)
        if total:
            raise ValueError("nonzero centroid")
    area = [0., 0., 0.]
    for a, b in zip(p, p[1:]+p[:1]):
        for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            d = a[j]*b[k]-a[k]*b[j]
            if Q(d) != Q(a[j])*Q(b[k])-Q(a[k])*Q(b[j]):
                raise ValueError("rounded edge")
            area[i] = _exact(area[i], d)
    exact = _area([tuple(map(Q, a)) for a in p])
    if tuple(area) != exact or exact[2] != R or exact[0] != 0:
        raise ValueError("area mismatch")
    x, y, z = area
    s = (x*x + y*y) + z*z
    norm = math.sqrt(s)
    low = (Q(math.nextafter(norm, 0.))+Q(norm))/2
    high = (Q(math.nextafter(norm, math.inf))+Q(norm))/2
    if not low**2 < Q(s) < high**2:
        raise ValueError("sqrt not strictly within rounding cell")
    return sum(v*v for v in exact), s, norm


def geometry(case):
    exact, _, stored = _norm(case)
    return exact >= Q(T)**2, stored >= T


def check(case, direct, cartesian):
    exact, s, stored = _norm(case)
    if (len(direct) != 22 or list(map(bits, direct)) != list(map(bits, cartesian))
            or any(not math.isfinite(v) for v in direct) or any(direct[-3:])):
        raise ValueError("probe disagreement or malformed field")
    if stored >= T:
        if abs(direct[0]+1.5) > 2.**-40 or not any(direct[1:]):
            raise ValueError("active ring missing")
    elif any(direct):
        raise ValueError("inactive ring contributed")
    e, _ = reference(case)
    return dict(exact_squared_margin=str(exact-Q(T)**2), squared=s.hex(),
                norm=stored.hex(), exact_active=exact >= Q(T)**2,
                stored_active=stored >= T, energy=direct[0], ideal=float(e),
                max_component=max(map(abs, direct[1:])))


def _words(case):
    body = [bits(x) for p in case.points for x in (*p, 0., 0., 0.)]
    row = [6, *case.ids, *map(bits, case.target), bits(case.midpoint), *body]
    return " ".join(map(str, row))+"\n"


def _run(program, digest, data, path):
    if sha256(program.read_bytes()).hexdigest() != digest:
        raise ValueError("unexpected diagnostic")
    path.mkdir()
    raw = data.encode("ascii")
    (path/"request").write_bytes(raw)
    result = subprocess.run([program.resolve()], input=raw, capture_output=True, timeout=30)
    (path/"stdout").write_bytes(result.stdout)
    (path/"stderr").write_bytes(result.stderr)
    (path/"exit").write_text(str(result.returncode)+"\n")
    result.check_returncode()
    if result.stderr:
        raise ValueError("unexpected diagnostic output")
    return [_decode(row, 22) for row in result.stdout.splitlines()]


def replay(direct, cartesian, out):
    out.mkdir()
    batch = list(cases())
    isolated = _run(direct, PROGRAM, "".join(map(_words, batch)), out/"direct")
    requests = "".join(rd3([c], False, [c]) for c in batch)
    search = _run(cartesian, SEARCH, requests, out/"cartesian")
    rows = [dict(k=k, **check(c, x, y))
            for k, c, x, y in zip(GRID, batch, isolated, search, strict=True)]
    (out/"results.json").write_text(json.dumps(rows, allow_nan=False, indent=2)+"\n")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("direct", "cartesian", "out"):
        parser.add_argument(name, type=Path)
    for row in replay(**vars(parser.parse_args())):
        print(row["k"], row["exact_active"], row["stored_active"], row["energy"], row["max_component"])
