"""Transfer of a represented dihedral guard to the exact stored-coordinate axis."""
from fractions import Fraction as Q
from math import nextafter
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def test_axis_interval_has_two_reachable_exact_sides_at_a_stored_tie():
    threshold = Q(2028240960365167, 2**104)
    z = 8e-9
    assert threshold == Q(1e-16)
    for y, short in [(nextafter(6e-9, 0.), True), (6e-9, False)]:
        exact = Q(y)**2 + Q(z)**2
        s = Q(y*y + z*z)
        assert s == threshold
        assert exact != threshold and (exact < threshold) == short
        error = Q(1, 2**49) * threshold + Q(1, 2**95)
        assert not (s < threshold - error or threshold + error <= s)


def test_axis_transfer_uses_live_endpoints_and_all_three_axis_differences():
    src = Path("roundoff/src")
    assert "pub mod DihedralMargin" in (src / "Lib.antt").read_text().splitlines()
    code = (src / "DihedralMargin.antt").read_text()
    for use in ("pub threshold_collision :", "pub axis_envelope :", "pub axis_transfer :",
                "D.Native ", "distance_envelope ", "post.15", "post.3", "post.4", "post.5"):
        assert use in code
    assert sum(".DihedralMargin." in v[1] for v in MUTATIONS) >= 4
