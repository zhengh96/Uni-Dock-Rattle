"""UDR-TOL01. Bound a local angle and its piecewise profile from four stored points."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
from io import StringIO
import json
import math
from pathlib import Path
import sys

from bench.cartesian_enumeration import _atoms, _box, _line
from bench.fold_check import PI
from bench.offset_review import cases
from ud2.protocol import write_batch


@dataclass(frozen=True)
class Decision:
    status: str
    side: int
    bounds: tuple[Q, Q] | None
    frame: str
    reason: str = ""


def stored(x):
    if (type(x) not in (int, float) or abs(x) > sys.float_info.max
            or not math.isfinite(x) or float(x) != x):
        raise ValueError("expected finite represented coordinates or parameters")
    return Q(x)


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return tuple(a[i-2]*b[i-1] - a[i-1]*b[i-2] for i in range(3))


def diff(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def rays(points):
    if len(points) != 4 or any(len(p) != 3 for p in points):
        raise ValueError("expected four triples")
    a, b, c, d = [tuple(map(stored, p)) for p in points]
    return diff(a, b), diff(c, b), diff(d, c)


def sqrt_bounds(value, bits):
    """Integer root on a grid adapted to the exponent, even below 2^-1074."""
    if not value:
        return Q(0), Q(0)
    power = (value.numerator.bit_length() - value.denominator.bit_length()) // 2
    step = Q(2)**(power-bits)
    scaled = value / (step*step)
    lo = math.isqrt(scaled.numerator // scaled.denominator) * step
    return lo, lo if lo*lo == value else lo+step


def atan_bounds(t, bits):
    """Consecutive alternating partial sums. Retain a relative remainder."""
    if not 0 <= t <= Q(1, 2):
        raise ValueError("outside local arctangent domain")
    if t == 0:
        return Q(0), Q(0)
    bound = t / (1 << bits)
    total = power = t
    i = 1
    while True:
        power *= -t*t
        term = power/(2*i+1)
        if abs(term) <= bound:
            return tuple(sorted((total, total+term)))
        total += term
        i += 1


def enclose(points, tolerance, *, bits=160):
    """Compare the real local offset with a positive represented tolerance."""
    tau = stored(tolerance)
    if tau <= 0 or type(bits) is not int or not 8 <= bits <= 512:
        raise ValueError("positive tolerance and 8..512 bits required")
    p, v, r = rays(points)
    q = dot(v, v)
    x = q*dot(p, r)-dot(p, v)*dot(r, v)
    triple = dot(cross(p, r), v)
    side = (triple > 0)-(triple < 0)
    minimum = min(q, *(q*dot(u, u)-dot(u, v)**2 for u in (p, r)))
    frame = "skip" if minimum < Q(1.e-16) else "retain"
    if minimum == 0 or x >= 0:
        reason = "degenerate" if minimum == 0 else "not on negative axis side"
        return Decision("unresolved", side, None, frame, reason)
    ratio2 = q*triple**2/x**2
    if ratio2 > Q(1, 16):
        return Decision("unresolved", side, None, frame, "outside local domain")
    left, right = sqrt_bounds(ratio2, bits)
    lo, hi = atan_bounds(left, bits)[0], atan_bounds(right, bits)[1]
    if hi <= tau:
        return Decision("flat", side, (lo, hi), frame)
    if tau < lo:
        return Decision("active", side, (lo, hi), frame)
    return Decision("unresolved", side, (lo, hi), frame, "interval overlaps tolerance")


def scaled_gradient(p, v, r):
    """Differentiate atan2(T sqrt(q), X) analytically. Return sqrt(q) dphi."""
    q, t = dot(v, v), dot(cross(p, r), v)
    pr, pv, rv = dot(p, r), dot(p, v), dot(r, v)
    x = q*pr - pv*rv
    denom = x*x + q*t*t
    for i in range(12):
        deltas = [tuple(int(i == 3*j+k) for k in range(3)) for j in range(4)]
        a, b, c, d = deltas
        dp, dv, dr = diff(a, b), diff(c, b), diff(d, c)
        dq = 2*dot(v, dv)
        dt = dot(cross(dp, r), v) + dot(cross(p, dr), v) + dot(cross(p, r), dv)
        dx = (dq*pr + q*(dot(dp, r)+dot(p, dr))
              - rv*(dot(dp, v)+dot(p, dv)) - pv*(dot(dr, v)+dot(r, dv)))
        yield (x*(q*dt+t*dq/2)-q*t*dx)/denom


def rounded(lo, hi):
    try:
        return float(lo) if float(lo) == float(hi) else None
    except OverflowError:
        return None


def expected(points, tolerance, kind, share, *, bits=160):
    """Return JSON-compatible evidence for the half-weighted Cartesian probe."""
    tau, s = stored(tolerance), stored(share)
    if type(kind) is not int or kind not in (0, 1) or tau >= math.pi/(2+kind) or s < 0:
        raise ValueError("invalid piecewise penalty")
    d = enclose(points, tolerance, bits=bits)
    row = dict(status=d.status, side=d.side, reason=d.reason, frame=d.frame,
               bounds=None if d.bounds is None else [[hex(x.numerator), hex(x.denominator)]
                                                     for x in d.bounds],
               reference=None)
    if d.status == "unresolved":
        return row
    if d.frame == "skip" or d.status == "flat" or not s:
        row["reference"] = [0.]*13
        return row
    p, v, r = rays(points)
    root_lo, root_hi = sqrt_bounds(dot(v, v), bits)
    width_lo, width_hi = [pi/(kind+2)-tau for pi in PI]
    lo, hi = d.bounds
    field = [rounded(s*(lo-tau)/(2*width_hi), s*(hi-tau)/(2*width_lo))]
    for g in scaled_gradient(p, v, r):
        force = -d.side*s*g/2
        field.append(rounded(*sorted((force/(width_hi*root_hi), force/(width_lo*root_lo)))))
    if None in field:
        row["reason"] = "field rounding or range unresolved"
    else:
        row["reference"] = field
    return row


def fixtures():
    """Retain previous positive tolerances, then add independent 3D controls."""
    for name, old in cases().items():
        if old.tau > 0 and old.weight == .5:
            yield name, ((0., old.a, 0.), (0., 0., 0.), (old.length, 0., 0.),
                         (old.length, -old.h, old.z)), old.tau, old.kind, old.share

    # Orthogonal projections in this oblique family give tan(delta)=2^-26/sqrt(3).
    left, right = sqrt_bounds(Q(1, 3*2**52), 192)
    nearest = rounded(atan_bounds(left, 192)[0], atan_bounds(right, 192)[1])
    if nearest is None:
        raise ArithmeticError("unable to construct oblique tolerance neighbors")
    for name, z in (("plus", 2.**-26), ("minus", -2.**-26)):
        points = ((1.25, -.75, .25), (0., 0., 0.), (1., 1., 1.), (-.5, 1.5, .5+z))
        for tag, tau in (("below", math.nextafter(nearest, 0.)), ("middle", nearest),
                         ("above", math.nextafter(nearest, math.inf))):
            for kind in (0, 1):
                yield f"oblique-{name}-{tag}-{kind}", points, tau, kind, 1.

    for side in (-1., 1.):
        # The exact mixed product survives cancellation of two rounded products.
        points = ((0., 1.+2.**-52, side), (0., 0., 0.), (1., 0., 0.),
                  (1., -1., side*(-1.+2.**-53)))
        yield f"cancel-{int(side)}", points, 2.**-55, 0, 1.
    tiny = math.ulp(0.)
    for tag, h, z in (("tip", 1., 0.), ("tiny-flat", 1., tiny), ("tiny-rise", .75, tiny)):
        yield tag, ((0., 1., 0.), (0., 0., 0.), (1., 0., 0.), (1., -h, z)), tiny, 0, 1.


def export(dest):
    dest.mkdir(mode=0o700)
    rows = {}
    for name, points, tau, kind, share in fixtures():
        row = expected(points, tau, kind, share)
        mol = _atoms(*points)
        mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
        mol.penalties = [(0, 1, 2, 3, kind, tau, share)]
        grid = abs(points[-1][1]) < 16.
        box = _box(32.)
        if not grid:
            box["size_y"] = 4*abs(points[-1][1])
        packet = StringIO()
        write_batch(packet, box, _line(14.), [mol])
        data = packet.getvalue().encode("ascii")
        path = dest/name
        path.mkdir()
        (path/"request").write_bytes(data)
        row.update(grid=grid, points=points, tolerance=tau, kind=kind, share=share,
                   request_sha256=hashlib.sha256(data).hexdigest())
        rows[name] = row
    manifest = dict(schema="UDR-TOL01", weight=.5, bits=160, rows=rows)
    raw = (json.dumps(manifest, indent=2, allow_nan=False)+"\n").encode("ascii")
    (dest/"expected.json").write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(export(parser.parse_args().destination))
