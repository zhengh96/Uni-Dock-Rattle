"""Distinguish order, the center charge and strain rounding on exact stored inputs."""
from fractions import Fraction as Q
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def ordered(words):
    s = 0.0
    for x in words:
        s += x
    return s


def test_centroid_before_internal_and_grouped_bias():
    big = 2.0**53
    external, center, internal = [big], [1.0], [-big]
    assert ordered(external + center + internal) == 0
    assert ordered(external + internal + center) == 1
    # Real wall at x = 0.1 on the upper side, exact stored coefficient 10.
    exact = Q.from_float(0.1) * 10
    assert 0 < exact - Q(ordered(center)) < Q(1, 2**53)
    anchors, rings = [-big, 1.0], [1.0]
    assert ordered(external + [ordered(anchors)] + rings) == 2
    assert ordered(external + [ordered(rings)] + [ordered(anchors)]) == 1
    assert ordered(external + internal + [ordered(anchors)] + rings) == -big + 2


def test_preserve_prefix_across_strain_and_addition_rounding():
    tiny = 2.0**-27
    product = (1 + tiny) * (1 - tiny)
    assert product == 1
    ideal = (1 + Q(tiny)) * (1 - Q(tiny))
    assert -1 + ideal == -Q(1, 2**54)
    assert -1 + product == 0
    # A zero nominal charge from the stored center cannot certify its true mean.
    mean = (Q(1) + Q(1 + 2.0**-52)) / 2
    assert float(mean) == 1.0
    assert (mean - 1) * 10 == Q(10, 2**53)


def test_cartesian_energy_end_binds_both_contact_programs():
    folder = Path(__file__).resolve().parents[1] / "roundoff/src"
    assert "pub mod CartesianEnergyEnd" in (folder / "Lib.antt").read_text()
    text = (folder / "CartesianEnergyEnd.antt").read_text()
    for call in ("Join.no_inner ", "Centroid.with_inner ", "End.tail ", "Join.append "):
        assert call in text
    controls = [goal for _, goal, _, _ in MUTATIONS if goal.startswith("DockRoundoff.CartesianEnergyEnd.")]
    assert set(controls) == {"DockRoundoff.CartesianEnergyEnd." + name for name in
                             ("compose", "plain", "centered")}
