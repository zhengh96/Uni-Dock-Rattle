"""Witness the pinned Rattle Near64 contract at a finite exp argument."""
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from functools import lru_cache
import math
import sys

RELATIVE = Q(1, 2**56)


def _twice(q):
    # Scale this positive tiny rational into [1/2, 2), where the first
    # rounding has 53 significant bits. Undo the shift exactly before RN.
    scale = 1 << (q.denominator.bit_length() - q.numerator.bit_length())
    return float(Q(float(q * scale)) / scale)


@lru_cache(maxsize=32768)
def _witnesses(argument):
    with localcontext() as ctx:
        ctx.prec = 100
        # Decimal.exp is correctly rounded. The adjacent decimals enclose
        # the exact real even when the small correction to 1 vanishes.
        center = Decimal(argument).exp()
        low, high = Q(center.next_minus()), Q(center.next_plus())
    # The inner interval is admissible for every value in the enclosure.
    # Accept only on an explicit rational witness, even near a midpoint.
    left, right = high * (1 - RELATIVE), low * (1 + RELATIVE)
    if left > right:
        raise ValueError("unresolved near64 enclosure")
    witnesses = (left, right)
    values = set(map(float, witnesses))
    if high <= sys.float_info.min:
        values.update(map(_twice, witnesses))
    return frozenset(values)


def verify_exp(argument, result):
    if not -3069. <= argument <= 3. or math.copysign(1., result) < 0. or result not in _witnesses(argument):
        raise ValueError(f"no near64 witness for exp({argument}) = {result}")
