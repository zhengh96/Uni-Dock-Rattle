"""Deterministic exploratory Gaussian probe, including mixed finite and overflowing axes."""
import itertools
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

from bench.check_narrow import bits, target


def offsets(sigma):
    m = math.ulp(0.)
    for t in (0., .5, 1., 2., 10., 26., 27., 28., 33., 38.5, 39., 42., 55.):
        for x in (m, 3*m, 2.**-1022, 2.**-600, sigma/8, 1.):
            yield x, -t*sigma, sigma/32
    for x in (m, 3*m, 2.**-1022, 2.**-600):
        yield x, 0., 0.


def cases():
    widths = (math.ulp(0.), 3*math.ulp(0.), 2.**-1022, 2.**-1021, 2.**-500,
              2.**-55, 9./16., 1., 2.**55, 2.**512, 2.**1022, sys.float_info.max)
    weights = (math.ulp(0.), 2.**-1022, 2.**-500, .5, 1., 1.4, 2.**52, 2.**485,
               2.**529, 2.**768, 2.**1022, 2.**1023, sys.float_info.max)
    for v, a, sign in itertools.product(widths, weights, (-1., 1.)):
        for xyz in offsets(math.sqrt(v)):
            yield sign*a, v, *xyz


def compare(rows, responses):
    bad = []
    worst = 0.
    over = fields = 0
    for i, (row, line) in enumerate(zip(rows, responses.splitlines(), strict=True)):
        for j, (ref, word) in enumerate(zip(target(row), line.split(), strict=True)):
            actual = struct.unpack(">d", struct.pack(">Q", int(word)))[0]
            if not math.isfinite(ref):
                over += 1
                continue
            fields += 1
            if not math.isfinite(actual) or not math.isclose(actual, ref, rel_tol=1.e-12,
                                                            abs_tol=4*math.ulp(0.)):
                bad.append([i, j, [z.hex() for z in row], ref.hex(), actual.hex()])
            elif abs(ref) >= sys.float_info.min:
                worst = max(worst, abs((actual-ref)/ref))
    report = dict(rows=len(rows), checked_finite=fields, outside_binary64=over,
                  max_relative_on_passing_normal_targets=worst, failures=len(bad))
    return report, bad


def main(program, directory):
    directory.mkdir()
    rows = list(cases())
    raw = "".join(" ".join(str(bits(z)) for z in row)+"\n" for row in rows)
    (directory/"inputs").write_text(raw)
    output = subprocess.run([program], input=raw, check=True, capture_output=True,
                            text=True, timeout=60)
    (directory/"responses").write_text(output.stdout)
    report, bad = compare(rows, output.stdout)
    print(json.dumps(report))
    (directory/"report.json").write_text(json.dumps(report, indent=2)+"\n")
    (directory/"failures.json").write_text(json.dumps(bad, indent=2)+"\n")
    if bad:
        print(bad[0])
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
