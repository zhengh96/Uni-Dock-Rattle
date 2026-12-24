"""Two strict sphere counts for placement, compared to exact dyadic distances."""

from fractions import Fraction as Q
import math
import subprocess

from bench.check_alignment import word


def cases():
    for r in (3.5, 8.):
        for x in (math.nextafter(r, 0.), r, math.nextafter(r, math.inf)):
            yield (x, 0., 0., 0., -0., 0.)
        for e in range(48, 1075):
            t = 2.**-e
            for axis in range(3):
                p = [0.] * 3
                p[axis] = r
                for step in (t, -t):
                    q = [0.] * 3
                    q[axis] = step
                    yield (*p, *q)
        # Near the boundary with more than one nonzero component.
        for i in range(1, 256):
            u = r*i/256
            v = math.sqrt(r*r-u*u)
            for y in (math.nextafter(v, 0.), v, math.nextafter(v, math.inf)):
                yield (u, y, 0., 0., 0., 0.)


def check(binary):
    rows = list(cases())
    text = "".join("shell " + " ".join(str(word(x)) for x in row) + "\n" for row in rows)
    proc = subprocess.run([binary], text=True, input=text, capture_output=True, timeout=40, check=True)
    mismatches = 0
    counts = {-11: 0, 1: 0, 0: 0}
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        q = sum((Q(x)-Q(y))**2 for x, y in zip(row[:3], row[3:], strict=True))
        exact = int(q < 64) - 12*int(q < Q(49, 4))
        s = sum((x-y)*(x-y) for x, y in zip(row[:3], row[3:], strict=True))
        mismatches += (int(s < 64.) - 12*int(s < 12.25)) != exact
        if int(line) != exact:
            raise ValueError(f"incorrect shell score for {row!r}")
        counts[exact] += 1
    return dict(rows=len(rows), rounded_mismatches=mismatches, counts=counts)
