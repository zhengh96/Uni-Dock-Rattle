"""One bound witness for the two rays and the weight used by the score."""
from pathlib import Path


def test_the_weight_and_tangent_share_the_same_positions_and_words():
    src = Path(__file__).resolve().parents[1]/"roundoff/src"
    s = " ".join((src/"RaySample.antt").read_text().split())
    assert "pub sample :" in s
    assert "Bounded angle.1 (nat 1)" in s
    assert "abs (real angle.1 - W.weight t) ≤ rat (bit 32)" in s
    assert "Bounds g (reference d h a)" in s
    assert s.count("N.direction_ray ") == 2
    assert "N.explicit_direction p.1 p.2 p.3 q.1 q.2 q.3 angle" in s
    assert "N.explicit_tangent left.1 right.1 angle.0 p.1 p.2 p.3 q.1 q.2 q.3 g" in s
    for call in ("analytical", "W.transfer", "switch_from_coordinates", "from_vectors"):
        assert call in s
    assert "pub mod RaySample" in (src/"Lib.antt").read_text()
