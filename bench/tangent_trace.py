"""First explicit tangent in Search::cartesian for the reviewed native image."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re

from bench.check_alignment import floating, word
from bench.check_explicit_gradient import WIDTH, dot, exact_branch, rays, smooth, staged

IMAGE = "9fde1ffc93e89696cdd228a3e986414cfc6cbf2bd5a13c4db99532c6d5d77960"


def check(text):
    lines = text.splitlines()
    parts = []
    caller = None
    for line, (pc, size) in zip(lines, (("526f0", 19), ("52728", 3), ("527b5", 9)), strict=True):
        match = re.fullmatch(rf"reach {pc} (50007|501b3)((?: [0-9a-f]{{16}}){{{size}}})", line)
        if not match or caller is not None and match[1] != caller:
            raise ValueError("unexpected tangent PC, caller or payload")
        caller = match[1]
        parts.append([int(x, 16) for x in match[2].split()])

    source, factors, gradient = parts
    row = tuple(map(floating, source[:9]))
    if not all(abs(x) <= 16384. for x in row):
        raise ValueError("outside the coordinate domain")
    for ray in rays(tuple(map(Fraction, row))):
        if dot(ray, ray) >= 64:
            raise ValueError("outside the ray domain")
    branch, result = staged(row)
    if branch != "ramp":
        raise ValueError("the represented geometry must select the ramp")
    x, y = rays(row)
    l, r = math.sqrt(dot(x, x)), math.sqrt(dot(y, y))
    u, v = [(1./l)*a for a in x], [(1./r)*a for a in y]
    inputs = (l, r, *u, *v, dot(u, v), WIDTH)
    scales = (result[0], -1./(WIDTH*l), -1./(WIDTH*r))
    if (source[9:] != list(map(word, inputs)) or factors != list(map(word, scales))
            or gradient != list(map(word, result[1:]))):
        raise ValueError("unexpected input, scale or tangent word")
    exact = exact_branch(row)
    # Only compare with a central difference on a smooth interior example.
    error = None
    if (exact == "ramp" and min(l, r) > .001 and 1.e-6 < result[0] < 1.-1.e-6):
        error = max(abs(a-b) for a, b in zip(result[1:], smooth(row)[1:], strict=True))
    return dict(caller=caller, represented=branch, exact=exact,
                gradient_words=len(gradient), max_absolute_difference=error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    print(json.dumps(check(parser.parse_args().trace.read_text()), allow_nan=False, sort_keys=True))
