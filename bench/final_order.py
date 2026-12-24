"""FINALORDER01. Check the private final ranking with synthetic tagged poses."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import permutations, zip_longest
import json
from math import copysign, isfinite, nextafter
from pathlib import Path
import subprocess

from bench.retention_selection import Row, choose
from bench.shortlist_tail import bits, line


@dataclass(frozen=True)
class Pose:
    tag: int
    x: float
    terms: tuple[float, float, float, float] = (0., 0., 0., 0.)


@dataclass(frozen=True)
class Panel:
    rows: tuple[Pose, ...]
    limit: int
    radius: float
    external: bool = False
    mask: bool = True


def key(row):
    """Round exact dyadic additions separately, retaining the sign of two -0s."""
    if len(row.terms) != 4 or not all(map(isfinite, row.terms)):
        raise ValueError("invalid score terms")
    value = row.terms[0]
    for term in row.terms[1:]:
        exact = Fraction(value) + Fraction(term)
        try:
            value = (-0. if not exact and copysign(1., value) < 0 and copysign(1., term) < 0
                     else float(exact))
        except OverflowError as exc:
            raise ValueError("nonfinite score") from exc
    return value


def winners(panel):
    if (type(panel.limit) is not int or not 0 <= panel.limit <= 8 or not 0 <= panel.radius <= 8 or
            type(panel.external) is not bool or type(panel.mask) is not bool or
            len(set(p.tag for p in panel.rows)) != len(panel.rows) or
            any(type(p.tag) is not int or not 0 <= p.tag < 8 or not abs(p.x) <= 16384
                for p in panel.rows)):
        raise ValueError("outside the tagged one-site panel")
    # Supply already rounded keys. Adding a same-sign zero preserves both zeros.
    rows = []
    for pose in panel.rows:
        value = key(pose)
        zero = copysign(0., value)
        rows.append(Row((pose.x,), (value, zero, zero, zero)))
    return choose(rows, panel.limit, panel.radius, (0,) if panel.mask else (), panel.external)


def panels():
    # All four keys tie. Their components and input order remain observable.
    tied = (Pose(7, 0., (3., 1., 0., -4.)), Pose(1, .75), Pose(4, 1.), Pose(2, 2.))
    for order in permutations(tied):
        for n in range(5):
            yield Panel(order, n, 1.)
        yield Panel(order, 4, 0.)
        yield Panel(order, 4, 1., mask=False)
    data = (Pose(6, 3., (2.**60, -2.**60, 1., 0.)), Pose(5, 3., (0., 0., .5, 0.)),
            Pose(4, 2.), Pose(3, 2., (-0.,) * 4), Pose(2, 1., (0., 0., 0., -2.**-1074)))
    for external in (False, True):
        for n in (1, 3, 5):
            yield Panel(data, n, 1., external)
        yield Panel(data, 5, 0., external)
        yield Panel((), 1, 1., external)
    for x in (nextafter(1., 0.), 1., nextafter(1., 2.)):
        yield Panel((Pose(1, 0.), Pose(0, x)), 2, 1.)
    yield Panel((Pose(3, 0.),), 3, 1.)


def replay(program, pin, dest):
    requests, expected = [], []
    for p in panels():
        order = winners(p)
        request = [p.limit, bits(p.radius), int(p.external), int(p.mask), len(p.rows)]
        for row in p.rows:
            request.extend((row.tag, bits(row.x), *map(bits, row.terms)))
        requests.append(line(request))
        answer = [len(order)]
        for i in order:
            row = p.rows[i]
            answer.extend(map(bits, (row.tag, row.x, *row.terms, key(row))))
        expected.append(line(answer))
    if sha256(program.read_bytes()).hexdigest() != pin:
        raise ValueError("program digest mismatch")
    dest.mkdir(mode=0o700)
    request = b"".join(requests)
    (dest / "request").write_bytes(request)
    (dest / "expected").write_bytes(b"".join(expected))
    result = subprocess.run([program.resolve()], input=request, cwd=dest,
                            capture_output=True, timeout=60)
    (dest / "response").write_bytes(result.stdout)
    (dest / "stderr").write_bytes(result.stderr)
    (dest / "exit").write_text(f"{result.returncode}\n")
    if result.returncode or result.stderr or sha256(program.read_bytes()).hexdigest() != pin:
        raise ValueError("failed diagnostic or changed executable")
    for i, (wanted, got) in enumerate(zip_longest(expected, result.stdout.splitlines(True))):
        if wanted != got:
            raise ValueError(f"case {i} differs (zero-based)")
    return dict(cases=len(expected), program=pin, request=sha256(request).hexdigest(),
                response=sha256(result.stdout).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("pin")
    parser.add_argument("dest", type=Path)
    print(json.dumps(replay(**vars(parser.parse_args())), sort_keys=True))
