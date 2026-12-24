"""Hold the direction branch fixed and differentiate a composed contact."""
from fractions import Fraction as Q
from pathlib import Path


def test_variable_weight_pullback_matches_a_scalar_derivative():
    # a(r) = -1/2 + 2r, base = 1 + 3r, W(p) = 1/4 - p/8.
    # Parameter z advances r by 5 and p by 7. Raw E(z) is
    # 7/8 + (15 + 5/2 + 7/16) z - 70/8 z² at z = 0.
    w, dw = Q(1, 4), -Q(7, 8)
    e = 1 - w/2
    cap = (10/(10+e))**2
    radial = (3 + 2*w)*cap*5
    angular = -cap*dw/2
    # Direct quotient rule for 10 E / (10 + E).
    dn = Q(287, 16)
    expected = (10*dn*(10+e)-10*e*dn)/(10+e)**2
    assert expected == radial + angular
    assert angular and radial and angular != radial
    assert expected != radial + angular/cap
    assert expected != 15*cap + angular


def test_write_uses_the_actual_update_and_two_model_signals():
    src = Path(__file__).resolve().parents[1]/"roundoff/src"
    text = (src/"RayWrite.antt").read_text()
    assert "G.Update" in text and "P.aligned" in text
    assert "W.adjust" in text and "W.projection_change" in text
    assert "W.radial_change" in text and "variation" in text
    assert "pub mod RayWrite" in (src/"Lib.antt").read_text()
