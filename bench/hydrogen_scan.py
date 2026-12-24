"""Check Cartesian gradients on unequal rays and a strict second winner."""
from decimal import Decimal as D, localcontext
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys


CASES = ("skew", "later")
DIRECTIONS = (True, False)


def points(case):
    # H0, D, H2, C, A. The skew fixture uses the RE-012 dyadic input.
    if case == "later":
        return [(0, .75, 0), (-1, 0, 0), (0, -.5, 0), (-2, 0, 0), (1, 0, 0)]
    if case != "skew":
        raise ValueError(case)
    u, v = (-37, -34, -38), (-22, 53, -26)
    def position(a, b):
        return tuple((a*x + b*y) / 1024 for x, y in zip(u, v, strict=True))
    return [position(3, 8), position(-16, 0), position(3, -8),
            position(-32, 0), position(16, 0)]


def inputs():
    for case, forward in product(CASES, DIRECTIONS):
        h, d, j, c, a = (" ".join(map(str, xyz)) for xyz in points(case))
        donor = (f"4 3 0 0 0  {h} 1 0 0 0 0  {d} 7 0 5 0 0 "
                 f"{j} 1 0 0 0 0  {c} 6 0 2 0 0  1 0 1 2 1 3")
        acceptor = f"1 0 0 0 0  {a} 8 0 10 0 0"
        rec, lig = (acceptor, donor) if forward else (donor, acceptor)
        yield f"RD3 -4 -4 -4 4 4 4 1 {rec} 1 {lig} 0 0 0\n"


def energy(x, winner, strength, repel):
    """Real scalar on the chosen branch, without a Cartesian derivative formula."""
    def square(i, j):
        return sum((p-q)**2 for p, q in zip(x[i], x[j], strict=True))

    def cap(raw):
        return 10 * raw / (10 + max(0, raw))

    left, right, da = square(1, winner), square(4, winner), square(1, 4)
    minus_cos = (da - left - right) / (2 * (left * right).sqrt())
    # In both fixtures the radial factor is saturated, the angle is on
    # its ramp and both heavy pairs overlap. The weight cancels the span.
    gap, carbon = D("3.5") - da.sqrt(), D("3.6") - square(3, 4).sqrt()
    if not (0 < minus_cos < D("0.76604444") and gap > D(".7") and carbon > 0):
        raise ValueError("reference left the fixture's smooth branches")
    r = D(".25") if repel else D(0)
    return cap(strength * minus_cos + r * gap**2) + cap(r * carbon**2)


def oracle(case, forward, first, strength, repel):
    # Differentiate a fixed selected branch, never the maximum at a tie.
    winner = first if case == "skew" else 2
    with localcontext() as ctx:
        ctx.prec = 88
        x = [list(map(D, p)) for p in points(case)]
        def value():
            return energy(x, winner, strength, repel)

        result = [float(value())]
        h = D("1e-25")
        for i in (range(4) if forward else (4,)):
            for j in range(3):
                old = x[i][j]
                x[i][j] = old + h
                plus = value()
                x[i][j] = old - h
                minus = value()
                x[i][j] = old
                result.append(float((plus - minus) / (2*h)))
        return result


def check(lines):
    cases = product(CASES, DIRECTIONS, (0, 2), (False, True), (-1, 0, 1))
    worst = 0.
    for row, (line, args) in enumerate(zip(lines, cases, strict=True)):
        case, forward, first, repel, strength = args
        target = oracle(case, forward, first, strength, repel)
        for j, (word, ref) in enumerate(zip(line.split(), target, strict=True)):
            if not re.fullmatch("[0-9a-f]{16}", word):
                raise ValueError(f"row {row} word {j} malformed")
            actual, = struct.unpack(">d", bytes.fromhex(word))
            delta = abs(actual-ref)
            if not math.isfinite(actual) or delta > 5e-14 or (ref == 0 and actual != 0):
                raise ValueError(f"row {row} word {j} {args}: {actual} != {ref}")
            worst = max(worst, delta)
    return worst


def capture(binary: Path):
    binary = binary.resolve(strict=True)
    digest = sha256(binary.read_bytes()).hexdigest()
    rows = []
    for text in inputs():
        proc = subprocess.run([binary], input=text, text=True, timeout=30,
                              check=True, capture_output=True)
        block = proc.stdout.splitlines()
        if proc.stderr or len(block) != 12:
            raise ValueError("unexpected diagnostic output")
        rows.extend(block)
    if sha256(binary.read_bytes()).hexdigest() != digest:
        raise ValueError("binary changed during execution")
    return dict(executable=digest, rows=rows)


def run(binary: Path):
    report = capture(binary)
    return dict(**report, maximum_absolute_error=check(report["rows"]))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
