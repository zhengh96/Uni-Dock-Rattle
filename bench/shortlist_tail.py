"""SHRT01. Compare Search::shortlist to position tests on a synthetic ranked list."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import copysign, inf, isfinite, nextafter
from pathlib import Path
import struct
import subprocess
import sys


@dataclass(frozen=True)
class Pose:
    chain: int
    energy: float
    x: float
    y: float  # x coordinate of heavy site 1

    def fields(self):
        return [self.chain, bits(self.energy), bits(self.x), bits(self.y)]


@dataclass(frozen=True)
class Case:
    states: tuple[Pose, ...]
    inner: bool
    pool: int
    write: int
    width: float
    radius: float = 0.


def bits(value):
    return int.from_bytes(struct.pack(">d", value), "big")


def choose(case):
    rows = case.states
    if (len(rows) > 8 or sorted(p.chain for p in rows) != list(range(len(rows))) or
            not 0 <= case.pool <= 8 or not 0 <= case.write <= 8 or
            not 0 <= case.radius <= 8 or not isfinite(case.width) or case.width < 0 or
            any(not isfinite(p.energy) or not abs(p.x) <= 16 or not abs(p.y) <= 16 for p in rows)):
        raise ValueError("outside the finite SHRT01 protocol")
    if not rows:
        return None

    # Enumerate feasible masks in descending priority, independent of greedy history.
    ordered = sorted(rows, key=lambda p: (p.energy, copysign(1., p.energy), p.chain))
    representatives = next(
        group for mask in product((True, False), repeat=len(rows))
        if (group := [p for p, keep in zip(ordered, mask) if keep])
        and all(abs(Fraction(p.x) - Fraction(q.x)) >= Fraction(case.radius)
                for i, p in enumerate(group) for q in group[i+1:]))
    inside = [p for p in representatives
              if abs(float(Fraction(p.x) + Fraction(p.y)) * .5) <= 1.]
    eligible = inside if case.inner and inside else representatives
    exact = Fraction(eligible[0].energy) + Fraction(case.width)
    try:
        limit = float(exact)  # round the rational sum once, nearest/even
    except OverflowError:
        if exact <= 0:
            raise
        limit = inf
    return [p.chain for i, p in enumerate(eligible)
            if (i < case.pool or i < case.write) and p.energy <= limit]


def cases():
    for locations, inner, width, (pool, write) in product(
            product((1., 2.), repeat=4), (False, True), (0., 1.),
            ((0, 2), (2, 1), (1, 1), (1, 4))):
        yield Case(tuple(Pose(i, (-4., -3., -3., -2.)[i], locations[i], locations[i])
                         for i in (2, 3, 1, 0)), inner, pool, write, width)
    yield Case((), True, 1, 1, 0.)
    yield Case((Pose(0, 0., 0., 0.),), True, 0, 0, 1.)
    signed = (Pose(0, 0., 2., 2.), Pose(1, -0., 2., -2.))
    for inner in (True, False):
        yield Case(signed, inner, 2, 1, 0.)
    odd = nextafter(1., inf)
    near = (Pose(0, odd, 0., 0.), Pose(1, nextafter(odd, inf), 0., 0.))
    for width in (nextafter(2.**-53, 0.), 2.**-53, nextafter(2.**-53, inf)):
        yield Case(near, True, 0, 2, width)
    for x in (nextafter(-1., -inf), -1., nextafter(-1., inf),
              nextafter(1., 0.), 1., nextafter(1., inf)):
        yield Case((Pose(0, -1., x, x), Pose(1, 0., 0., 0.)), True, 0, 2, 0.)
    large = sys.float_info.max
    yield Case((Pose(0, large / 2., 0., 0.), Pose(1, large, 0., 0.)), True, 1, 2, large)
    yield Case((Pose(0, 0., 1.25, 1.25), Pose(1, 1., 1., 1.), Pose(2, 2., -1., -1.)),
               True, 2, 1, 2., radius=1.)


def line(words):
    return (" ".join(map(str, words)) + "\n").encode("ascii")


def replay(program, pin, dest):
    request, expected = bytearray(), bytearray()
    fixtures = list(cases())
    for case in fixtures:
        ids = choose(case)
        rows = {p.chain: p for p in case.states}
        request += line([int(case.inner), case.pool, case.write, bits(case.width),
                         bits(case.radius), len(rows)] + [w for p in case.states for w in p.fields()])
        expected += b"none\n" if ids is None else line(
            [len(ids)] + [w for i in ids for w in rows[i].fields()])
    if sha256(program.read_bytes()).hexdigest() != pin:
        raise ValueError("program digest differs")
    dest.mkdir(mode=0o700)
    (dest / "request").write_bytes(request)
    (dest / "expected").write_bytes(expected)
    result = subprocess.run([program.resolve()], cwd=dest, capture_output=True,
                            input=bytes(request), timeout=60)
    (dest / "stdout").write_bytes(result.stdout)
    (dest / "stderr").write_bytes(result.stderr)
    (dest / "exit").write_text(f"{result.returncode}\n")
    if result.returncode or result.stderr or sha256(program.read_bytes()).hexdigest() != pin:
        raise ValueError("diagnostic failed or executable changed")
    if result.stdout != expected:
        from itertools import zip_longest
        lines = zip_longest(expected.splitlines(True), result.stdout.splitlines(True))
        i = next(i for i, (a, b) in enumerate(lines) if a != b)
        raise ValueError(f"shortlist differs at case {i} (zero-based)")
    return dict(program=pin, cases=len(fixtures), request=sha256(request).hexdigest(),
                output=sha256(expected).hexdigest())


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("program", type=Path)
    args.add_argument("pin")
    args.add_argument("dest", type=Path)
    print(json.dumps(replay(**vars(args.parse_args())), sort_keys=True))
