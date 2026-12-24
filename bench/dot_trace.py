"""Validate first-hit vector and ramp records for the native 22c31bc image."""
from fractions import Fraction
import re

from bench.check_alignment import floating, word
from bench.check_dot3 import DOT_BUDGET
from bench.check_explicit_angle import SPAN, target


def validate(text):
    rows = []
    errors = []
    for (pc, count), line in zip((("52afa", 7), ("52b25", 7), ("52b50", 8)),
                                 text.splitlines(), strict=True):
        if not re.fullmatch(rf"reach 0x{pc}(?: [0-9a-f]{{16}}){{{count}}}", line):
            raise ValueError("unexpected instruction or register list")
        row = tuple(int(s, 16) for s in line.split()[2:])
        inputs = tuple(map(floating, row[:6]))
        if not all(abs(x) <= 2 for x in inputs):
            raise ValueError("component outside the dot theorem")
        a, b, c, x, y, z = inputs
        if row[6] != word((a*x + b*y) + c*z):
            raise ValueError("inconsistent ordered dot product")
        exact = sum(Fraction(u)*Fraction(v) for u, v in zip(inputs[:3], inputs[3:], strict=True))
        errors.append(abs(Fraction(floating(row[6])) - exact))
        if abs(exact) > Fraction(3, 2) or errors[-1] > DOT_BUDGET:
            raise ValueError("dot product outside the composed guarantee")
        rows.append(row)

    first, interior, output = rows
    if -SPAN < floating(first[6]) < 0 and first != interior:
        raise ValueError("a first ramp hit must reach the division")
    cosine = floating(interior[6])
    if not -SPAN < cosine < 0 or interior != output[:7]:
        raise ValueError("ramp operands changed or outside the ramp")
    if output[7] != word(float(target(cosine)[0])):
        raise ValueError("incorrect rounded weight")
    # Only the weight is observed here. No register evidence about the partial.
    if not -SPAN + DOT_BUDGET < exact < -DOT_BUDGET:
        raise ValueError("observed ramp too close to an exact corner")
    error = abs(Fraction(floating(output[7])) - target(exact)[0])
    if error > Fraction(1, 2**41):
        raise ValueError("weight error exceeds the composed guarantee")
    return dict(first=first[6], interior=interior[6], weight=output[7],
                max_dot_error=float(max(errors)), weight_error=float(error))
