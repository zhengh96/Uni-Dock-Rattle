"""Independent witnesses for the conditional normalization theorem."""
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pytest


def bit(e):
    return Fraction(1, 2**e)


def dec(x):
    return Decimal(x.numerator) / x.denominator


def residuals(r, x, y, u):
    q = x*x + y*y
    assert r >= bit(20)
    assert abs(q - r*r) <= bit(46) * r*r
    assert abs(u*r - x) <= bit(37) * r
    with localcontext() as ctx:
        ctx.prec = 110
        t = dec(q).sqrt()
        v = dec(x) / t
        assert abs(v) <= 1
        length, direction = abs(t - dec(r)) / dec(r), abs(dec(u) - v)
        assert length <= dec(bit(46)) and direction <= dec(bit(36))
        return length, direction


@pytest.mark.parametrize("scale", [bit(20), Fraction(1)])
@pytest.mark.parametrize("sign", [-1, 1])
def test_irrational_diagonal_and_tightening(scale, sign):
    # Stored values for sqrt(2) and its reciprocal, with both signs of x.
    r = Fraction.from_float(float.fromhex("0x1.6a09e667f3bcdp+0")) * scale
    u = Fraction.from_float(float.fromhex("0x1.6a09e667f3bcdp-1")) * sign
    length, direction = residuals(r, sign*scale, scale, u)
    assert 0 < length < dec(bit(52)) and 0 < direction < dec(bit(52))

    # Both input residuals contribute with the same sign. These rational
    # intermediates exercise the lemma, not a claim about a particular CPU.
    x = sign * (1 - bit(47) - bit(96))
    assert 0 < x*x + bit(49)**2 < (1 - bit(47))**2
    length, direction = residuals(scale, x*scale, bit(49)*scale, x - sign*bit(37))
    assert length > dec(bit(47)) and direction > dec(bit(37))


def test_removed_premises_have_exact_counterexamples():
    # Each row drops one condition in order: positive scale, nonnegative
    # root, matching component sign, unit component magnitude.
    t0 = 1 - bit(47)
    for r, t, v, u in [(0, 0, 0, 1), (1, -1, -1, 1), (1, 1, 1, -1),
                        (1, t0, 4096, 4096*t0)]:
        x = v*t
        assert abs(t*t - r*r) <= bit(46)*r*r
        original = (r >= bit(20), t >= 0, abs(u*r - x) <= bit(37)*r, abs(v) <= 1)
        assert sum(original) == 3
        assert r >= 0 and abs(v) <= 4096
        assert original[2] or u*r + x == 0
        assert abs(u - v) > bit(36)


# Direct substitutions in the theorem statement, for no-cache AnTT replays.
MUTATIONS = (
    ("bit 20 ≤ᵣ r → Q.abs", "Q.𝟘 ≤ᵣ r → Q.abs"),
    ("𝟘 ≤ t → t * t ≡ rat q", "t ≤ 𝟘 → t * t ≡ rat q"),
    ("Q.abs (u *ᵣ r -ᵣ x)", "Q.abs (u *ᵣ r -ᵣ Q.neg x)"),
    ("v * t ≡ rat x → abs v ≤ 𝟙", "v * t ≡ rat x → abs v ≤ rat (Q.nat 4096)"),
    ("abs (t - rat r) ≤ rat (bit 46 *ᵣ r)", "abs (t - rat r) ≤ rat (bit 47 *ᵣ r)"),
    ("abs (rat u - v) ≤ rat (bit 36)", "abs (rat u - v) ≤ rat (bit 37)"),
)


def test_mutations_address_the_real_normalization_statement():
    source = Path(__file__).resolve().parents[1] / "roundoff/src/RayReal.antt"
    text = source.read_text()
    statement = text.split("pub normalize :", 1)[1].split("\nnormalize ", 1)[0]
    assert "(r q x u : ℚ) (t v : ℝ)" in statement
    for before, after in MUTATIONS:
        assert text.count(before) == 1 and before in statement and after not in statement
