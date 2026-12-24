"""UDR-CUTENERGY01. Bound a positive cut rise directly from a cosine residual."""
import argparse
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from bench.fold_check import PI


TOL01 = "86484a20851dc16a5389a9583f4f7d864a63a2952fed8ec8f72cd48e4bf486e9"
LOSSES = frozenset({
    "drop--1", "drop-1", "plane", "active-small-normal", "kind1-drop",
    *(f"oblique-{s}-middle-{kind}" for s in ("plus", "minus") for kind in (0, 1)),
})


@dataclass(frozen=True)
class Estimate:
    status: str
    slice: str
    terms: int
    rise: tuple[Q, Q] | None = None
    word: float | None = None
    target: tuple[Q, Q] | None = None
    energy: float | None = None
    ramp: float | None = None
    reason: str = ""


def represented(x):
    if (type(x) not in (int, float) or abs(x) > sys.float_info.max
            or not math.isfinite(x) or float(x) != x):
        raise ValueError("expected a finite represented value")
    return Q(x)


def root(q):
    """Nonnegative root enclosed on an exponent-relative grid."""
    if not q:
        return Q(0), Q(0)
    step = Q(2)**((q.numerator.bit_length() - q.denominator.bit_length()) // 2 - 120)
    lower = step * math.isqrt(q // (step*step))
    return lower, lower if lower*lower == q else lower + step


def rounded(lo, hi):
    if not 0 <= lo <= hi:
        raise ArithmeticError("invalid nonnegative interval")
    try:
        left, right = float(lo), float(hi)
    except OverflowError:
        return None
    return left if left == right and math.isfinite(left) else None


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return tuple(a[i]*b[j] - a[j]*b[i] for i, j in ((1, 2), (2, 0), (0, 1)))


def _geometry(points):
    if len(points) != 4 or any(len(p) != 3 for p in points):
        raise ValueError("expected four triples")
    a, b, c, d = [tuple(map(represented, p)) for p in points]
    u, v, w = [tuple(x-y for x, y in zip(end, start, strict=True))
               for end, start in ((b, a), (c, b), (d, c))]
    left, right = cross(u, v), cross(v, w)
    q = dot(v, v)
    return q, dot(left, right), dot(left, w), min(q, dot(left, left), dot(right, right))


def _arcsine(z):
    if not 0 <= z <= Q(1, 2):
        raise ArithmeticError("outside local sine inverse")
    z2 = z*z
    lower = z * (1 + z2/6 + 3*z2*z2/40)
    return lower, lower + z*z2**3/(1-z2)


def _height(p, low, high):
    # sin(delta + tau) uses only nonnegative terms. The residual is
    # evaluated exactly before division, even below the binary64 range.
    lo = root(p*(1-high))[0] + root((1-p)*low)[0]
    hi = root(p*(1-low))[1] + root((1-p)*high)[1]
    return _arcsine((p-high)/hi)[0], _arcsine((p-low)/lo)[1]


def estimate(points, tolerance, kind, share, *, terms=8):
    """Return a certified enclosure or a named exit. Energy includes weight 1/2."""
    tau, s = represented(tolerance), represented(share)
    if (type(kind) is not int or kind not in (0, 1) or not 0 < tau < math.pi/(kind+2)
            or s < 0 or type(terms) is not int or not 1 <= terms <= 8):
        raise ValueError("invalid penalty or term cap")
    q, x, t, minimum = _geometry(points)
    y2 = q*t*t
    x2 = x*x
    if x >= 0 or minimum == 0 or y2 * 2**38 > x2:
        return Estimate("outside", "outside", 0, reason="frame, quadrant or angle")
    ideal = (1 <= q <= 4 and -4096 <= x <= Q(-1, 8)
             and abs(t) < 2 and y2 * 2**40 <= x2 and s <= 2**24)
    group = "skip" if minimum < Q(1.e-16) else "ideal" if ideal else "other"
    p = y2 / (x2 + y2)
    low, high = Q(0), Q(1)
    total, term = Q(0), Q(1, 2)
    reason = "unresolved sign"
    for k in range(1, terms + 1):
        term *= 4*tau*tau / (2*k*(2*k-1))
        if k % 2:
            total += term
            high = min(high, total)
        else:
            total -= term
            low = max(low, total)
        if p <= low:
            zero = Q(0), Q(0)
            return Estimate("flat", group, k, zero, 0., zero, 0., 0.)
        if p <= high:
            continue
        lo, hi = _height(p, low, high)
        if (hi-lo)*2**80 > lo:
            reason = "insufficient relative precision"
            continue
        word = rounded(lo, hi)
        w0, w1 = (pi/(kind+2) - tau for pi in PI)
        energy = (Q(0), Q(0)) if group == "skip" else (s*lo/(2*w1), s*hi/(2*w0))
        value = rounded(*energy)
        if word is not None and value is not None:
            width = math.pi/(kind+2) - float(tau)
            ramp = 0. if group == "skip" else (float(s) * word / width) * .5
            return Estimate("active", group, k, (lo, hi), word, energy, value, ramp)
        reason = "binary64 rounding unresolved"
    return Estimate("unresolved", group, terms, reason=reason)


def _fraction(pair):
    return Q(*(int(x, 16) for x in pair))


def review(directory):
    raw = (directory / "expected.json").read_bytes()
    if sha256(raw).hexdigest() != TOL01:
        raise ValueError("different TOL01 digest")
    records = {}
    for name, row in json.loads(raw)["rows"].items():
        if sha256((directory / name / "request").read_bytes()).hexdigest() != row["request_sha256"]:
            raise ValueError("changed synthetic request")
        got = estimate(row["points"], row["tolerance"], row["kind"], row["share"])
        entry = dict(status=got.status, slice=got.slice, terms=got.terms, reason=got.reason)
        records[name] = entry
        if got.word is None:
            entry["agrees"] = False
            continue
        delta = tuple(map(_fraction, row["bounds"]))
        ref = tuple(max(Q(0), d - Q(row["tolerance"])) for d in delta)
        lo, hi = got.rise
        target = row["reference"][0]
        entry.update(
            agrees=(row["status"] == got.status and (row["frame"] == "skip") == (got.slice == "skip")
                    and max(lo, ref[0]) <= min(hi, ref[1]) and rounded(*ref) == got.word
                    and target.hex() == got.energy.hex()),
            rise=got.word.hex(), relative_width=float((hi-lo)/lo) if lo else 0.,
            energy=got.energy.hex(), ramp=got.ramp.hex(), ramp_matches=got.ramp.hex() == target.hex(),
            previous_loss=name in LOSSES)
    if len(records) != 31 or not LOSSES <= records.keys():
        raise ValueError("missing synthetic controls")
    passed = (all(x["agrees"] for x in records.values())
              and all(float.fromhex(records[k]["energy"]) > 0 for k in LOSSES))
    return dict(reference=TOL01, passed=passed, records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    result = review(args.fixtures)
    data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with args.report.open("xb") as stream:
        stream.write(data)
    print(sha256(data).hexdigest())
    sys.exit(0 if result["passed"] else 1)
