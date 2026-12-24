"""Check all Cartesian components of two tied explicit hydrogen scans."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys


def request(forward, axis):
    # The identity orientation retains the historical RD3 bytes.
    def xyz(x, y):
        return " ".join(map(str, ((x, y, 0), (0, x, y), (y, 0, x))[axis]))

    donor = (f"4 3 0 0 0  {xyz(0, .5)} 1 0 0 0 0  {xyz(-1, 0)} 7 0 5 0 0 "
             f"{xyz(0, -.5)} 1 0 0 0 0  {xyz(-2, 0)} 6 0 2 0 0  1 0 1 2 1 3")
    acceptor = f"1 0 0 0 0  {xyz(1, 0)} 8 0 10 0 0"
    rec, lig = (acceptor, donor) if forward else (donor, acceptor)
    return f"RD3 -4 -4 -4 4 4 4 1 {rec} 1 {lig} 0 0 0\n"


def reference(forward, first, strength, *, repel=False, axis=0):
    # Exactly differentiate -cos(D-H,A-H) on the winning branch.
    # Scaling the weight by the represented width cancels its reciprocal.
    sign = 1 if first == 0 else -1
    # Two independently capped contacts, D--A and C--A, with overlaps
    # 3.5 - 2 and 3.6 - 3. Only the former has a hydrogen-bond term.
    repulsion = Q(1, 4) if repel else Q(0)
    da = strength * Q(3, 5) + repulsion * Q(3, 2)**2
    ca = repulsion * Q(3, 5)**2
    scale = 10 / (10 + max(Q(0), da))
    other = 10 / (10 + ca)
    factor = strength * scale**2
    donor_x = 3 * repulsion * scale**2 - factor * Q(8, 25)
    carbon_x = Q(6, 5) * repulsion * other**2
    grad = [[0, 0, 0] for _ in range(4 if forward else 1)]
    if forward:
        grad[1] = [donor_x, factor * Q(16*sign, 25), 0]
        grad[first] = [0, -factor * Q(32*sign, 25), 0]
        grad[3][0] = carbon_x
    else:
        grad[0] = [-donor_x - carbon_x, factor * Q(16*sign, 25), 0]
    return [float(da * scale + ca * other)] + [
        float(row[(i - axis) % 3]) for row in grad for i in range(3)]


def check(line, forward, first, strength, *, repel=False, axis=0):
    target = reference(forward, first, strength, repel=repel, axis=axis)
    tokens = line.split()
    if len(tokens) != len(target) or not all(re.fullmatch("[0-9a-f]{16}", x) for x in tokens):
        raise ValueError("unexpected number or encoding of binary64 words")
    values = [struct.unpack(">d", bytes.fromhex(x))[0] for x in tokens]
    errors = []
    for i, (actual, expected) in enumerate(zip(values, target, strict=True)):
        error = abs(actual-expected)
        if not math.isfinite(actual) or error > 5e-14 or (expected == 0 and actual != 0):
            raise ValueError(f"word {i} differs at {axis=} {forward=} {first=} {strength=} {repel=}: {actual} != {expected}")
        errors.append(error)
    return max(errors)


def run(binary: Path):
    binary = binary.resolve(strict=True)
    digest = sha256(binary.read_bytes()).hexdigest()
    rows = []
    for axis, forward in product(range(3), (True, False)):
        text = request(forward, axis)
        result = subprocess.run([binary], input=text, text=True, stdout=subprocess.PIPE,
                                timeout=30, check=True)
        order = [(i, k, p) for i in (0, 2) for p in (False, True) for k in (-1, 0, 1)]
        for (first, strength, repel), line in zip(order, result.stdout.splitlines(), strict=True):
            worst = check(line, forward, first, strength, repel=repel, axis=axis)
            rows.append(dict(axis=axis, forward=forward, first=first, strength=strength, repel=repel,
                             request_sha256=sha256(text.encode()).hexdigest(),
                             raw=line, error=worst))
    if sha256(binary.read_bytes()).hexdigest() != digest:
        raise ValueError("binary changed during execution")
    return dict(executable=digest, rows=rows, words=sum(len(row["raw"].split()) for row in rows),
                maximum_absolute_error=max(row["error"] for row in rows))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
