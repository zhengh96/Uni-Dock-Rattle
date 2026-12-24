"""Independent rational controls and local proof mutation fixtures."""
from fractions import Fraction
from itertools import product
import math
from pathlib import Path
import sys

from scripts.row_reuse_proof import CONTROLS
from scripts.proof_audit import MUTATIONS


def test_row_guard_and_three_faults_run_in_the_regular_proof_suite():
    lib = Path(__file__).parents[1] / "roundoff/src/Lib.antt"
    assert lib.read_text().splitlines().count("pub mod RowReuse") == 1
    for name, old, new in CONTROLS:
        assert MUTATIONS.count(("roundoff", f"DockRoundoff.RowReuse.{name}", old, new)) == 1


def test_strict_planes_match_the_original_hit_implication():
    values = (0., -0., math.ulp(0.), -math.ulp(0.), 2**-54, -2**-54,
              8., -8., 2.**56, -2.**56, sys.float_info.max, -sys.float_info.max)
    for p, q in product(values, repeat=2):
        if (Fraction(p) - Fraction(q))**2 < 64:
            assert not (q < p - 8 or p + 8 < q)
        assert math.isfinite(p - 8) and math.isfinite(p + 8)


def test_both_rounded_planes_need_equality():
    # The smallest nonzero binary64 offset suffices.
    for sign in (-1., 1.):
        p, q = sign * math.ulp(0.), sign * 8.
        assert (p - q)**2 == 64
        assert p + q == q
        assert (Fraction(p) - Fraction(q))**2 < 64
        assert Fraction(q)**2 == 64
        assert q == p - 8 or q == p + 8


def test_a_strict_plane_needs_a_second_cutoff():
    p = (0., 0., 0.)
    for q in ((7., 7., 0.), (8., 0., 0.)):
        assert not any(v < a - 8 or a + 8 < v for a, v in zip(p, q, strict=True))
        assert sum((Fraction(a) - Fraction(v))**2 for a, v in zip(p, q, strict=True)) >= 64


def test_misrouting_z_to_second_comparison_loses_a_fast_hit():
    p = q = (0., 8., -8.)
    assert sum((a - v)**2 for a, v in zip(p, q, strict=True)) == 0
    assert q[2] < p[1] - 8
    assert not q[1] < p[1] - 8


def test_strict_source_and_mutant_targets():
    source = (Path(__file__).parents[1] / "roundoff/src/RowReuse.antt").read_text()
    assert source.count("pub retained :") == 1
    assert source.count("pub strict_witness :") == 1
    assert source.count("pub planes :") == 1
    assert source.count("pub fast :") == 1
    for target, old, new in CONTROLS:
        assert source.count(old) == 1 and old != new
        assert source.count(f"pub {target} :") == 1
