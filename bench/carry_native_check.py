"""One numeric_probe stream for both open spheres and the signed coefficients."""
import argparse
import hashlib
from itertools import islice
import json
import math
from pathlib import Path
import subprocess

from bench import check_bins, check_cavity, check_radius, check_surface
from bench.check_alignment import word

OUTER = 64 << 2148
INNER = 49 << 2146
RADII = (2., 2.)


def cases():
    """Deterministic, finite binary64 words in the intersection of the command domains."""
    for row in islice(check_cavity.cases(), 3):
        yield row
    for row in islice(check_surface.cases(), 2):
        yield row[:6]
    t = math.ulp(0.)
    for radius in (3.5, 8.):
        for offset in (-t, -0., t):
            a = (radius, 16384., -16384.)
            b = (offset, 16384., -16384.)
            for i in range(3):
                p, q = a[i:]+a[:i], b[i:]+b[:i]
                yield (*p, *q)
                yield (*q, *p)
        for step in (-2.**-42, -2.**-44, 2.**-44, 2.**-42):
            yield (radius+step, 0., 0., 0., 0., 0.)
        for z in (2.**-537, 2.**-536):
            yield (radius, 0., 0., t, 2.**-536, z)
    yield (8., 0., 0., t, 2.**-535, t)
    for offset in (-t, 0., t):
        yield (3., 1.5, 1., offset, 0., 0.)
    for x in (0., 4., 9.):
        yield (x, 0., 0., 0., -0., 0.)


def rounded(row):
    x, y, z = (a-b for a, b in zip(row[:3], row[3:], strict=True))
    return x*x + y*y + z*z


def requests(rows):
    lines = []
    for row in rows:
        bins = check_bins.request(row)
        words = bins.removeprefix("bins ")
        lines.extend(("norm "+words, f"band {word(rounded(row))}\n", bins,
                      check_surface.request(row+RADII), "shell "+words))
    return "".join(lines).encode("ascii")


def numbers(line, count):
    values = tuple(map(int, line.split()))
    if len(values) != count or line != " ".join(map(str, values)):
        raise ValueError(f"expected {count} canonical signed integers")
    return values


def check_row(row, norm, band, bins, surface, shell):
    """Compare the five visible results to the original coordinates, not to each other alone."""
    left, right = map(check_bins.scale, row[:3]), map(check_bins.scale, row[3:])
    q = sum((x-y)**2 for x, y in zip(left, right, strict=True))
    s = rounded(row)
    sq, radius = numbers(norm, 2)
    if sq != word(s) or not 0 <= radius < 1 << 64:
        raise ValueError("squared displacement or radius word")
    check_radius.verify(s, radius)
    error = check_bins.scale(s) - (64 << 1074)
    if band != f"{int(error < -(1 << 1034))} {int(error > 1 << 1034)}":
        raise ValueError("outer band")

    bit, *digits = numbers(bins, 162)
    check_bins.verify(row, bins)
    # Rebase the observed 8 Å polynomial. The 3.5 Å polynomial is a
    # prediction, because shell does not return its internal coefficients.
    digits[82] += (OUTER-INNER) >> (26*82)
    if sum(d << (26*i) for i, d in enumerate(digits)) != q-INNER:
        raise ValueError("rebased polynomial")
    carry = 0
    for d in digits:
        carry = (carry+d) // (1 << 26)
    if (carry < 0) != (q < INNER):
        raise ValueError("rebased carry")
    inside, _ = check_surface.verify(row+RADII, surface)
    if inside != (q < OUTER) or bit != int(inside):
        raise ValueError("inconsistent outer sign")
    if inside and numbers(surface, 2)[0] != radius:
        raise ValueError("surface radius differs from norm")
    if shell != str(int(q < OUTER) - 12*int(q < INNER)):
        raise ValueError("shell score")
    return q, s


def verify(rows, output):
    if not rows or not output.endswith(b"\n"):
        raise ValueError("empty panel or incomplete reply")
    lines = output[:-1].decode("ascii").split("\n")
    if len(lines) != 5*len(rows):
        raise ValueError("wrong number of replies")
    counts = {key: dict(less=0, equal=0, greater=0, rounded_wrong=0) for key in ("outer", "inner")}
    for i, row in enumerate(rows):
        try:
            q, s = check_row(row, *lines[5*i:5*i+5])
        except ValueError as error:
            raise ValueError(f"case {i} at reply {5*i+1}..{5*i+5}: {error}") from error
        for name, cutoff, threshold in (("outer", OUTER, 64.), ("inner", INNER, 12.25)):
            counts[name]["less" if q < cutoff else "equal" if q == cutoff else "greater"] += 1
            counts[name]["rounded_wrong"] += (s < threshold) != (q < cutoff)
    return dict(rows=len(rows), replies=len(lines), **counts)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def receipt(pin, payload, stdout, stderr, status):
    return (json.dumps(dict(binary=pin, request=digest(payload), stdout=digest(stdout),
                            stderr=digest(stderr), status=status), sort_keys=True)+"\n").encode()


def run(binary, out, pin):
    """Create a new archive, executing the same opened Linux file that was hashed."""
    payload = requests(tuple(cases()))
    with binary.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pin:
            raise ValueError("wrong binary digest")
        out.mkdir()
        (out/"request").write_bytes(payload)
        fd = stream.fileno()
        try:
            proc = subprocess.run([f"/proc/self/fd/{fd}"], pass_fds=(fd,), input=payload,
                                  capture_output=True, timeout=30, check=False)
            status, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as error:
            status, stdout, stderr = "timeout", error.stdout or b"", error.stderr or b""
        except OSError as error:
            status, stdout, stderr = "launch error", b"", str(error).encode()
    (out/"stdout").write_bytes(stdout)
    (out/"stderr").write_bytes(stderr)
    record = receipt(pin, payload, stdout, stderr, status)
    (out/"receipt.json").write_bytes(record)
    if status != 0 or stderr:
        raise ValueError(f"probe status {status}, stderr bytes {len(stderr)}")
    verify(tuple(cases()), stdout)
    return digest(record)


def replay(out, pin, seal):
    """Recompute both the full request and the per-row reference without executing a probe."""
    if out.is_symlink() or {p.name for p in out.iterdir()} != {"request", "stdout", "stderr", "receipt.json"}:
        raise ValueError("unexpected archive")
    if any(p.is_symlink() or not p.is_file() for p in out.iterdir()):
        raise ValueError("nonregular member")
    rows = tuple(cases())
    payload = (out/"request").read_bytes()
    stdout = (out/"stdout").read_bytes()
    record = (out/"receipt.json").read_bytes()
    if payload != requests(rows) or (out/"stderr").read_bytes():
        raise ValueError("wrong request or nonempty diagnostics")
    if digest(record) != seal or receipt(pin, payload, stdout, b"", 0) != record:
        raise ValueError("receipt differs from expected successful execution")
    return verify(rows, stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="action")
    live = sub.add_parser("run")
    live.add_argument("binary", type=Path)
    saved = sub.add_parser("replay")
    saved.add_argument("--receipt", required=True)
    for p in (live, saved):
        p.add_argument("directory", type=Path)
        p.add_argument("--sha256", required=True)
    args = parser.parse_args()
    seal = run(args.binary, args.directory, args.sha256) if args.action == "run" else args.receipt
    counts = replay(args.directory, args.sha256, seal)
    print(json.dumps(dict(receipt=seal, binary=args.sha256, **counts), sort_keys=True))


if __name__ == "__main__":
    main()
