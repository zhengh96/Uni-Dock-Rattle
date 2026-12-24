"""Check first-hit register words from the reviewed 59f91e3 donor-direction ELF."""
import re

from bench.check_alignment import floating, word
from bench.check_explicit_angle import SPAN, target


def validate(text):
    addresses = ("52b03", "52b0d", "52b25", "52b4c", "52b50")
    rows = []
    for address, row in zip(addresses, text.splitlines(), strict=True):
        match = re.fullmatch(rf"reach 0x{address} ([0-9a-f]{{16}}) ([0-9a-f]{{16}})", row)
        if not match:
            raise ValueError("wrong instruction or missing binary64 word")
        cosine, operand = (int(x, 16) for x in match.groups())
        if not abs(floating(cosine)) <= 2:
            raise ValueError("cosine outside the theorem domain")
        rows.append((cosine, operand))

    # Each temporary breakpoint fires once. The first two comparisons need
    # not belong to the same call as the first interior division.
    if any(value != word(-float(SPAN)) for _, value in rows[:3]):
        raise ValueError("unexpected lower threshold")
    # These requests run single-threaded. If a comparison falls through,
    # no other call can supply the first hit at the next breakpoint.
    if ((floating(rows[0][0]) > -SPAN and rows[0][0] != rows[1][0])
            or (floating(rows[1][0]) < 0 and rows[1][0] != rows[2][0])):
        raise ValueError("cosine changed on comparison fallthrough")
    if floating(rows[1][0]) <= -SPAN:
        raise ValueError("second comparison on the lower flat branch")
    interior = floating(rows[2][0])
    if not -SPAN < interior < 0 or not rows[2][0] == rows[3][0] == rows[4][0]:
        raise ValueError("inconsistent ramp input")
    if rows[3][1] != word(float(SPAN)):
        raise ValueError("wrong divisor in the low lane")
    if rows[4][1] != word(float(target(interior)[0])):
        raise ValueError("wrong rounded direction weight")
