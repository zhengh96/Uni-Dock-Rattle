"""Replay the masked centroid handoff from a pinned, single-frame observation."""
from fractions import Fraction as Q
import hashlib
import json

from bench.run import digest

from bench.check_alignment import word
from bench.centroid_trace import check, decode, exact, rounded, validate

HALF_MIN = Q(1, 2**1075)
NEGATIVE_ZERO = 1 << 63


def add(a, b):
    if a == b == NEGATIVE_ZERO:
        return NEGATIVE_ZERO
    return word(rounded(exact(a) + exact(b)))


def coordinate(xs, total, mean, lo, hi, slope):
    # Follow the ordered CartesianEnergy majorant, including gradual underflow.
    magnitude = error = Q(0)
    seen = 0
    for bits in xs:
        span = magnitude + abs(exact(bits))
        if span > 2**1020:
            raise ValueError("sum exceeds the proved addition domain")
        loss = span / 2**53 + HALF_MIN
        magnitude = span + loss
        error += loss
        seen = add(seen, bits)
    if seen != total:
        raise ValueError("ordered coordinate sum disagrees")
    if abs(exact(total)) > 2**1019 or max(map(abs, (mean, lo, hi))) > 16384:
        raise ValueError("wall or scale outside theorem domain")
    radius = error + abs(exact(total)) / 2**51 + HALF_MIN
    a = sum(map(exact, xs), Q(0)) / len(xs)
    if abs(mean - a) > radius:
        raise ValueError("exact mean outside proved enclosure")

    def wall(x):
        return 10 * max(lo - x, x - hi, Q(0))

    delta = wall(mean) - wall(a)
    # Maximize W(a) + g (y-a) - W(y). For g=0 the lower face also minimizes W.
    witness = hi if slope == 10 else lo
    gap = wall(a) + slope * (witness - a)
    eligible = mean + radius <= lo or hi <= mean - radius or (
        lo <= mean - radius and mean + radius <= hi)
    if abs(delta) > 10 * radius or not 0 <= gap <= 20 * radius or (eligible and gap):
        raise ValueError("wall transfer bound violated")
    chosen = 10 * ((a > hi) - (a < lo))
    return eligible, chosen != slope, delta, gap, radius


def audit(words, data):
    active = validate(words)["count"]
    frame = decode(words)
    old, new = data["before"], data["after"]
    n = len(old)
    if (len(new) != n or data["sizes"] != [n, n, n]
            or any(type(k) is not int for k in data["sizes"])):
        raise ValueError("inconsistent site, coordinate and gradient lengths")
    for rows, width in ((old, 7), (new, 3)):
        for row in rows:
            if len(row) != width or any(type(k) is not int or not 0 <= k < 2**64 for k in row):
                raise ValueError("malformed site observation")
            for k in (row[1:] if width == 7 else row):
                exact(k)
    selected = [row for row in old if row[0]]
    if len(selected) != active:
        raise ValueError("mask count disagrees")
    shares = frame[5][1:]
    for prior, after in zip(old, new, strict=True):
        expected = [add(u, v) for u, v in zip(prior[4:], shares, strict=True)] if prior[0] else prior[4:]
        if expected != after:
            raise ValueError("centroid gradient write disagrees")

    means = [frame[1][1], frame[2][0], frame[3][0]]
    axes = [coordinate([row[i+1] for row in selected], frame[0][3+i], exact(means[i]),
                       exact(frame[0][6+i]), exact(frame[0][9+i]), exact(frame[4][2+i]))
            for i in range(3)]
    stable, different, delta, gap, radius = zip(*axes, strict=True)
    return dict(rows=n, active=active, stable_axes=sum(stable), different_slopes=sum(different),
                absolute_energy_bound=float(10 * sum(radius)), energy_change=float(sum(delta)),
                support_gap=float(sum(gap)))


def fingerprint(folder):
    """The reference digest must come from an independently retained observation."""
    names = ("request", "gdb.exit", "gdb.log", "words", "sites.json", "response")
    return hashlib.sha256(b"".join(bytes.fromhex(digest(folder / key)) for key in names)).hexdigest()


def replay(binary, folder, reference, previous, sealed):
    if fingerprint(folder) != sealed:
        raise ValueError("centroid observation fingerprint mismatch")
    if (folder / "gdb.exit").read_bytes() != b"0\n":
        raise ValueError("debugger exit was not successful")
    log = (folder / "gdb.log").read_bytes().splitlines(keepends=True)
    if b"".join(line for line in log if line.startswith(b"reach ")) != (folder / "words").read_bytes():
        raise ValueError("frame differs from debugger log")
    check(binary, folder, reference)
    if (folder / "words").read_bytes() != previous.read_bytes():
        raise ValueError("centroid frame changed between observations")
    return audit((folder / "words").read_text(), json.loads((folder / "sites.json").read_text()))
