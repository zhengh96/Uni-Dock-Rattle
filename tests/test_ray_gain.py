"""Independent witnesses for the signed inverse-length gain."""
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path


def bit(exponent):
    return Fraction(1, 2**exponent)


WIDTH = Fraction.from_float(0.76604444)
SLOPE = -1 / WIDTH


def test_reciprocal_identity_fixes_width_sign_and_ray_length():
    assert WIDTH == Fraction(6899914909066481, 2**53)
    assert Fraction("0.76604444") * -SLOPE != 1
    for t in [bit(20), 1, 2]:
        gain = -1 / (WIDTH*t)
        assert gain < 0 and gain*t == SLOPE
        assert -gain*t != SLOPE
    assert 2*SLOPE != SLOPE  # dropping the inverse length at q=4
    assert 0*SLOPE != SLOPE  # the identity cannot include q=0


def test_length_envelope_includes_both_extremes():
    guard = Fraction.from_float(1.e-6)
    for r in [bit(20), guard, 1, 8, 65536, 2**512]:
        p = -1 / (WIDTH*r)
        assert abs(p) <= 1500000
        for sign in (-1, 1):
            t = r * (1 + sign*bit(46))
            assert abs(t-r) == bit(46)*r
            k = SLOPE / t
            assert (p-k)*t == p*(t-r)
            assert abs(p-k) <= bit(24)
            if r <= guard:
                assert abs(p-k) > bit(26)
    assert abs(SLOPE / guard) > 1300000
    assert abs(SLOPE / bit(21)) > 1500000
    assert abs(SLOPE / guard - SLOPE / (guard*(1-bit(44)))) > bit(24)
    assert abs(-SLOPE - SLOPE) > bit(24)


def test_irrational_length_at_a_diagonal():
    with localcontext() as ctx:
        ctx.prec = 110
        width = Decimal.from_float(0.76604444)
        r = Decimal.from_float(float.fromhex("0x1.6a09e667f3bcdp+0"))
        t = Decimal(2).sqrt()
        assert 0 < abs(t-r) <= Decimal(2)**-46*r
        assert 0 < abs(-1/(width*r) + 1/(width*t)) <= Decimal(2)**-24


MUTATIONS = (
    ("same_width", "G.width *ᵣ D.gain ≡ Q.𝟙", "(76604444 // 100000000) *ᵣ D.gain ≡ Q.𝟙"),
    ("gain_identity", "gain q = rat (Q.neg D.gain) * inv_sqrt q", "gain q = rat D.gain * inv_sqrt q"),
    ("gain_identity", "gain q = rat (Q.neg D.gain) * inv_sqrt q", "gain q = rat (Q.neg D.gain)"),
    ("gain_identity", "gain_identity : (q : ℚ) → Q.𝟘 <ᵣ q", "gain_identity : (q : ℚ) → Q.𝟘 ≤ᵣ q"),
    ("bridge", "bit 20 ≤ᵣ r → Q.𝟘 <ᵣ q", "bit 21 ≤ᵣ r → Q.𝟘 <ᵣ q"),
    ("bridge", "abs (sqrt (rat q) - rat r) ≤ rat (bit 46 *ᵣ r)",
               "abs (sqrt (rat q) - rat r) ≤ rat (bit 44 *ᵣ r)"),
    ("bridge", "abs (rat {R = ℝ} (G.ideal r)) ≤ rat (nat 1500000)",
               "abs (rat {R = ℝ} (G.ideal r)) ≤ rat (nat 1300000)"),
    ("bridge", "abs (rat (G.ideal r) - gain q) ≤ rat (bit 24)",
               "abs (rat (G.ideal r) - gain q) ≤ rat (bit 26)"),
    ("bridge", "abs (rat (G.ideal r) - gain q) ≤ rat (bit 24)",
               "abs (rat (Q.neg (G.ideal r)) - gain q) ≤ rat (bit 24)"),
)


def test_gain_mutations_target_the_real_transfer():
    text = (Path(__file__).resolve().parents[1] / "roundoff/src/RayGain.antt").read_text()
    assert "pub bridge : (r q : ℚ)" in text
    for name, before, after in MUTATIONS:
        assert name + " :" in text and text.count(before) == 1 and before != after
