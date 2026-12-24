"""Counterexamples for composing the rounded force factor and weighted total."""
from fractions import Fraction
import math
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_a_rounded_factor_can_erase_a_representable_update():
    d = math.ulp(0.)
    w, slope, jac = .5, d, 2.**40
    exact = Fraction(w) * Fraction(slope) * Fraction(jac)
    observed = (w * slope) * jac
    assert observed == 0. and exact == Fraction(1, 2**1035)
    # After rounding the first product, the remaining products are exact.
    # A half-subnormal charge only on the final output cannot cover it.
    assert exact > Fraction(1, 2**1075)
    assert exact == Fraction(1, 2**1075) * Fraction(jac)


def test_termwise_scaling_moves_the_total_by_one_ulp():
    term = 2.**-52
    assert (1 + term * .5) + term * .5 == 1.
    assert 1 + .5 * (term + term) == math.nextafter(1., 2.)


def test_fields_share_the_factor_and_final_uses_one_subtotal():
    assert "pub mod StrainFields" in (SRC / "Lib.antt").read_text().splitlines()
    text = (SRC / "StrainFields.antt").read_text()
    for term in ("pub multiply :", "pub write :", "pub finish :", "N.strain_write",
                 "N.strain_finish", "E.from_zero", "E.preserve", "bit 1075"):
        assert term in text
    assert sum(".StrainFields." in row[1] for row in MUTATIONS) >= 5


def test_finish_cannot_replace_the_reference_subtotal_with_zero():
    # The stored weight, subtotal, product and final addition are exact.
    # Replacing only the real reference moves the target by 1/2.
    half = Fraction(1, 2)
    actual = 0. + .5 * (0. + 1.)
    # Substituting (0,0) also erases the subtotal uncertainty. Both
    # remaining charges use the actual half-unit intermediate product.
    charge = half * Fraction(1, 2**53) + Fraction(1, 2**1075)
    assert actual == half and abs(actual - half * 0) > 2 * charge
    assert any(name == "DockRoundoff.StrainFields.finish"
               and old.endswith("p (subtotal rows))") and new.endswith("p (𝟘, 𝟘))")
               for _, name, old, new in MUTATIONS)
