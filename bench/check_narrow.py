"""Compare isolated Cartesian Gaussian terms with high-precision real distances."""
import argparse
from decimal import Decimal, localcontext
import json
import math
from pathlib import Path
import struct
import subprocess


def bits(value):
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def cases():
    m = math.ulp(0.)
    sigma = 2.**-537
    yield 0., m, m, 0., 0.
    yield 1., m, 0., 0., 0.
    yield 1., m, m, -m, 0.
    yield 1., 2.**-1026, 2.**-520, 0., 0.
    yield 1., m, sigma/2, 0., 0.
    yield 1., m, 28*sigma, 0., 0.
    yield m, m, 2*sigma, 0., 0.
    yield 2.**52, 2.**-1022, 27*2.**-511, 4*2.**-511, 0.
    yield 2.**768, m, 39*sigma, 0., 0.
    yield 2.**-1021, 2.**55, 1024., 0., 0.
    for width in (m, 3*m, 2.**-1060, 2.**-1024, math.nextafter(2.**-1022, 0.),
                  2.**-1022, 1., 4.):
        for a in (-1., 0.25, 2.):
            for t in (0., 0.5, 1., 3., 12., 28.):
                z = math.sqrt(width) * t
                yield a, width, z/8., -z, z/4.

    # The first tail lies six minimum subnormals away with late rescaling.
    # The second family mixes a vanishing scaled axis with a finite force.
    for sign in (1., -1.):
        amplitude = sign * float.fromhex("0x1.9673f56ac64bfp+529")
        yield amplitude, m, 38.5*sigma, 0., 0.
        for i in range(3):
            coords = [2.**-600, 2.**512, 0.]
            yield sign * 2.**1022, 2.**1022, *(coords[i:] + coords[:i])

    for sign in (1., -1.):
        yield sign * 2.**1023, 9./16., m, 0., 0.
        yield sign * 1.4, m, m, 0., 0.


def target(row):
    with localcontext() as ctx:
        ctx.prec = 100
        a, width, *x = map(Decimal.from_float, row)
        e = a * (-sum(v*v for v in x) / width).exp()
        return tuple(map(float, (e, *(-2*v*e/width for v in x))))


def check(program):
    rows = list(cases())
    request = "".join(" ".join(str(bits(v)) for v in row) + "\n" for row in rows)
    raw = subprocess.run([program], input=request, check=True, capture_output=True,
                         timeout=30, text=True)
    worst = 0.
    for row, line in zip(rows, raw.stdout.splitlines(), strict=True):
        for n, (wanted, word) in enumerate(zip(target(row), line.split(), strict=True)):
            result = struct.unpack(">d", struct.pack(">Q", int(word)))[0]
            if not math.isfinite(result) or not math.isclose(result, wanted, rel_tol=1.e-12,
                                                            abs_tol=4*math.ulp(0.)):
                raise ValueError(f"case {row}, field {n}: {result} expected {wanted}")
            if wanted:
                worst = max(worst, abs((wanted - result) / wanted))
    return dict(cases=len(rows), largest_relative=worst)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    print(json.dumps(check(parser.parse_args().program.resolve()), sort_keys=True))
