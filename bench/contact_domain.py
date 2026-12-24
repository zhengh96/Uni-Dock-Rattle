"""Check the radius domain of strict binary64 contacts.

Run python3 -m bench.contact_domain build/dev_numeric. This checks rational
inequalities used in a case argument and replays directed examples. It is
independent of the AnTT audit and does not prove the executable.

Assume finite inputs of magnitude at most 16384, round-to-nearest-even,
gradual underflow, separate products and a left-associated sum. Let X_i
be each exact unsigned difference, D_i its rounded magnitude, B_i the
rounded square of D_i, q = sum X_i². For q < 64 all D_i <= 8. Use U, the
spacing immediately above 64, as the unit of squared-distance error.
"""
import argparse
import ast
from fractions import Fraction as Q
import hashlib
from itertools import permutations, product
import json
import math
from pathlib import Path
import subprocess

from bench.check_alignment import word
from bench.check_radius import verify as verify_sqrt


def _radii():
    source = (Path(__file__).resolve().parents[1] / "physics/src/topology.rs").read_text()
    table = source.split("pub const RADII: [f64; 21] = ", 1)[1].split(";", 1)[0]
    return tuple(ast.literal_eval(table))


RADII = _radii()
U = Q(1, 2**46)
H = Q(1, 2**51)
A = float.fromhex("0x1.6a09e667f3bcdp+2")

# S: D <= 4. M: 4 < D <= sqrt(32). L: sqrt(32) < D <= 8.
# Only upward errors matter. D-X <= w H, and B-D² <= e U. At an upper
# endpoint the lower neighbour sets the upward error, e.g. D = 4.
W = {"S": Q(1, 2), "M": 1, "L": 1}
E = {"S": Q(1, 16), "M": Q(1, 8), "L": Q(1, 4)}


def _require(condition, case):
    if not condition:
        raise ValueError(f"invalid contact bound for {case}")


def _upper(axes, limit):
    # D²-X² <= 2 X w H + H². Cauchy with sum X² < 64 bounds the
    # linear contribution in units of U by sqrt(sum w²) / 2.
    room = limit - sum(E[i] for i in axes) - len(axes) * H**2 / U
    _require(room > 0 and 4 * room**2 > sum(W[i]**2 for i in axes), axes)


def check_bounds():
    """Check exact scalar inequalities for all 27 ordered (S,M,L) triples."""
    a = Q(A)
    _require((a - 2*H)**2 < 32 < a*a, "first L")
    _require(32 + U/4 < a*a < 32 + 3*U/4, "rounded A² = 32 + U/2")
    # If X² < c U for c <= 1, then X < 1 and D is small. Its rounded
    # square is below (c + small_error) U.
    small_error = H/U + H**2/U + E["S"]
    checked = 0
    for axes in product("SML", repeat=3):
        checked += 1
        if axes.count("L") >= 2:
            # Two L values must both be A. The next value is A + 2H.
            _require((a-H)**2 + (a+H)**2 > 64, axes)
            # The third B is below a half-ulp at 32. It disappears if
            # added to either B = 32 + U/2, or to their sum 64 + U.
            _require((64 - 2*(a-H)**2)/U + small_error < Q(1, 4), axes)
            continue
        if "L" in axes and "S" not in axes:
            # Two M values require X >= 4 + H each. Impossible for q < 64.
            _require((a-H)**2 + 2*(4+H)**2 > 64, axes)
            continue

        # Let T = B0+B1 before rounding and P = RN(T).
        # P <= 64 gives P-T <= U/4. Therefore P+B2 < 64 + 3U/2.
        _upper(axes, Q(5, 4))

        # P > 64 requires T > 64 + U/2 (tie rounds down to 64).
        # With both D > 4, each B is a multiple of U/4, so the excess
        # is at least 3U/4. In either case the upper bound forces
        # P = 64 + U and X2² < 3U/8. Adding B2 cannot reach the next tie.
        excess = Q(1, 2) if "S" in axes[:2] else Q(3, 4)
        _upper(axes[:2], excess + Q(3, 8))
        _require(excess + Q(3, 8) < Q(3, 2), axes)
        _require(Q(3, 8) + small_error < Q(1, 2), axes)

    # One ulp above 64 stays below the squared midpoint to nextafter(8,+inf).
    midpoint = (Q(8) + Q(math.nextafter(8., math.inf))) / 2
    _require(64 + U < midpoint**2 < 64 + 2*U, "square root midpoint")
    # Positive squared sum s >= 2^-1074 implies normal r >= 2^-537.
    # B_i <= s by monotonicity. next(s) <= 2s, next(r) <= 3r/2, so
    # D_i² <= 3s/2 <= (3/2)(5/4)² r², including subnormal s.
    _require(Q(3, 2) * Q(5, 4)**2 < 4, "projection")
    # Monotonicity of rounded addition and subtraction reduces all
    # represented radii in [0,8] to two endpoints for each atomic pair.
    for i, j in product(RADII, repeat=2):
        _require(-6 <= 0. - (i+j) <= 8. - (i+j) <= 6, (i, j))
    return checked


def evaluate(coords):
    """Compute exact q and rounded s, r. Round each operation separately."""
    x = [Q(a)-Q(b) for a, b in zip(coords[:3], coords[3:], strict=True)]
    xx, yy, zz = (float(Q(float(v))**2) for v in x)
    xy = float(Q(xx) + Q(yy))
    s = float(Q(xy) + Q(zz))
    r = math.sqrt(s)
    verify_sqrt(s, word(r))
    return sum(v*v for v in x), s, r


def cases():
    # Same first sum at 64+U, with and without a final carry to 64+2U.
    for t in (0., 7*2.**-54, math.nextafter(2.**-51, 0.), 2.**-51):
        for z in (0., 2.**-25, 2.**-24, math.sqrt(2.**-47)):
            for axes in permutations(((A,t), (A,t), (z,0.))):
                p, q = zip(*axes, strict=True)
                yield p + q
    for x in (0., math.ulp(0.), 2.**-538, 2.**-537, 1.125*2.**-537, 8.):
        yield (x, 0., 0., 0., 0., 0.)
    # Points on a lattice of squared displacements. Approach the lower
    # midpoint of each rounded difference from its upper side.
    for i in range(65):
        for j in range(65-i):
            p = tuple(map(math.sqrt, (i, j, 64-i-j)))
            b = tuple(math.nextafter((v-math.nextafter(v, 0.))/2, 0.) for v in p)
            yield p + b


def check(binary):
    digest = hashlib.sha256(Path(binary).read_bytes()).hexdigest()
    rows = list(dict.fromkeys(cases()))
    extrema = [(A, A, 0., 7*2.**-54, 7*2.**-54, 0.), (0.,)*6]
    samples = [(c, RADII[1], RADII[2]) for c in rows]
    samples.extend((c, i, j) for c, i, j in product(extrema, RADII, RADII))
    lines = []
    for coords, a, b in samples:
        fields = " ".join(str(word(v)) for v in coords)
        lines.extend((f"norm {fields}", f"surface {fields} {word(a)} {word(b)}"))
    result = subprocess.run([binary], input="\n".join(lines)+"\n", text=True,
                            capture_output=True, timeout=30, check=True)
    answers = result.stdout.splitlines()
    if len(answers) != len(lines):
        raise ValueError("unexpected probe output count")
    interior, above, exterior_two = set(), set(), set()
    for (coords, a, b), norm, surface in zip(samples, answers[::2], answers[1::2], strict=True):
        q, s, r = evaluate(coords)
        if norm != f"{word(s)} {word(r)}":
            raise ValueError(f"rounded norm mismatch for {coords}")
        expected = "outside"
        if q < 64:
            gap = r - (a+b)
            expected = f"{word(r)} {word(gap)}"
            _require(s <= 64+U and r <= 8 and abs(gap) <= 6, coords)
            if r > 0:
                _require(r >= 2.**-537 and all(abs(x-y) <= 2*r for x, y in
                         zip(coords[:3], coords[3:], strict=True)), coords)
            interior.add(coords)
            if s > 64:
                above.add(coords)
        elif s == 64+2*U:
            exterior_two.add(coords)
        if surface != expected:
            raise ValueError(f"strict contact or gap mismatch for {coords}, {a}, {b}")
    if not above or not exterior_two:
        raise ValueError("missing one-ulp interior or two-ulp exterior witness")
    return dict(axis_cases=check_bounds(), binary_sha256=digest, probes=len(samples),
                site_pairs=len(RADII)**2, distinct_coordinates=len(rows),
                interior=len(interior), interior_above_64=len(above),
                exterior_two_ulps=len(exterior_two))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    print(json.dumps(check(parser.parse_args().binary.resolve(strict=True))))
