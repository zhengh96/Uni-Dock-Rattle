"""Joint tail arithmetic controls, including schedules invisible at the endpoint."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_energy_agreement_does_not_certify_field_order():
    # Two anchor writes share a destination. Swapping them leaves the
    # scalar sum unchanged and changes the result on that atom.
    rows = [(1.0, 1.0), (1.0, -(2.0**53))]

    def evaluate(items):
        score, field = 0.0, 2.0**53
        for term, delta in items:
            score += term
            field += delta
        return score, field

    assert evaluate(rows) == (2.0, 0.0)
    assert evaluate(reversed(rows)) == (2.0, 1.0)


def test_contact_prefix_must_precede_the_suffix():
    # The anchor subtotal is already rounded. The live ring cancels
    # the prefix. Moving the suffix in front restores the lost unit.
    prefix = 2.0**53
    anchor, ring = 1.0, -prefix
    assert (prefix + anchor) + ring == 0.0
    assert (anchor + ring) + prefix == 1.0


def test_degenerate_ring_and_active_zero_are_distinct():
    # A degenerate ring still adds positive zero to the energy. A live
    # zero write changes the sign on a previously negative-zero field.
    assert (-0.0 + 0.0).hex() == (0.0).hex()
    assert (-0.0).hex() != (-0.0 + 0.0).hex()
    assert (-0.0 + -0.0).hex() == (-0.0).hex()
    assert [w for w in (0.0, -0.0, 1.0) if w != 0.0] == [1.0]
    updates = [(1, 0.0), (1, 0.0)]
    per_site = [delta for site, delta in updates if site == 1]
    assert len(per_site) == 2 and all(delta.hex() == (0.0).hex() for delta in per_site)
    assert (-0.0 + per_site[0]).hex() == ((-0.0 + per_site[0]) + per_site[1]).hex()


def test_joint_witness():
    # Anchor +1, one degenerate ring, live ring -1, one skipped penalty
    # then one active penalty. Site 0 receives all three kinds of write.
    score = ((0.0 + (0.0 + 1.0)) + 0.0) - 1.0
    field = [1.0] * 5
    for index in (0, 0, 0, 1, 2, 3):
        field[index] += 1.0
    assert score + 1.0 * (0.0 + 1.0) == 1.0
    assert field == [4.0, 2.0, 2.0, 2.0, 1.0]


def test_join_declarations():
    source = (ROOT / "roundoff/src/CartesianTailJoin.antt").read_text()
    for name in ("anchors", "rings", "split", "finish", "join", "degenerate",
                 "disabled", "occurrences", "zero_write", "witness"):
        assert f"pub {name} :" in source
