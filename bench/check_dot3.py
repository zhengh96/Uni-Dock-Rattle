"""Independent rational checks for the ordered dot product and explicit direction."""
from collections import Counter
from fractions import Fraction
import math
import random
import subprocess

from bench.check_explicit_angle import SPAN, target
from bench.check_alignment import floating, word


DOT_BUDGET = Fraction(1, 2**46)


def check_margin(exact, weight, partial):
    ideal, slope = target(exact)
    if exact + DOT_BUDGET <= -SPAN or DOT_BUDGET <= exact:
        if (weight, partial) != (ideal, slope):
            raise ValueError("wrong flat branch outside the rounding margin")
        return "low" if exact < 0 else "high"
    if -SPAN + DOT_BUDGET < exact and exact + DOT_BUDGET < 0:
        if (abs(Fraction(weight) - ideal) > Fraction(1, 2**41)
                or abs(Fraction(partial) - slope) > Fraction(1, 2**42)):
            raise ValueError("interior direction exceeds the composed bound")
        return "ramp"
    return "uncertain"


def cases():
    yield 0.5, -2.**-55, -0.5, 1., 1., 1.
    yield -float(SPAN), 2.**-55, 0., 1., 1., 1.
    yield 0.5, -0.5, -2.**-55, 1., 1., 1.
    yield -0., -0., -0., 1., 1., 1.
    yield 2., 2., 2., -2., -2., -2.
    for c in (-float(SPAN), 0.):
        for shift in (-math.inf, c, math.inf):
            yield math.nextafter(c, shift), 0., 0., 1., 0., 0.
    rng = random.Random(35427)
    for _ in range(2048):
        yield tuple(rng.uniform(-2., 2.) for _ in range(6))


def validate(executable, *, pass_fds=()):
    inputs = list(cases())
    payload = "".join("direction " + " ".join(str(word(x)) for x in row) + "\n" for row in inputs)
    proc = subprocess.run([executable], input=payload, text=True, capture_output=True,
                          check=True, timeout=60, pass_fds=pass_fds)
    maximum = Fraction(0)
    margins = Counter()
    slope_changes = 0
    for row, line in zip(inputs, proc.stdout.splitlines(), strict=True):
        a, b, c, x, y, z = row
        rounded = (a*x + b*y) + c*z
        exact = sum(Fraction(u)*Fraction(v) for u, v in zip(row[:3], row[3:], strict=True))
        maximum = max(maximum, abs(Fraction(rounded) - exact))
        expected = (rounded, *(float(q) for q in target(rounded)))
        actual = tuple(map(int, line.split()))
        if actual != tuple(map(word, expected)):
            raise ValueError(f"incorrect direction for {row}")
        if abs(exact) <= Fraction(3, 2):
            cosine, weight, partial = map(floating, actual)
            if abs(cosine) > 2:
                raise ValueError("rounded dot product escaped the direction domain")
            margins[check_margin(exact, weight, partial)] += 1
            slope_changes += (partial == 0) != (target(exact)[1] == 0)
    if maximum > DOT_BUDGET:
        raise ValueError("dot error budget exceeded")
    bad = ["", "0 " * 5, "0 " * 7, "0 0 0 0 0 x"]
    for i in range(6):
        for x in (math.inf, -math.inf, math.nan, math.nextafter(2., 3.), math.nextafter(-2., -3.)):
            row = [0] * 6
            row[i] = word(x)
            bad.append(" ".join(map(str, row)))
    for text in bad:
        run = subprocess.run([executable], input=f"direction {text}\n", text=True,
                             capture_output=True, timeout=10, pass_fds=pass_fds)
        if run.returncode != 2 or run.stdout:
            raise ValueError("malformed or out-of-domain direction was accepted")
    return dict(cases=len(inputs), bounded=sum(margins.values()), max_error=float(maximum),
                branches=dict(margins), changed_derivative_branch=slope_changes, rejected=len(bad))
