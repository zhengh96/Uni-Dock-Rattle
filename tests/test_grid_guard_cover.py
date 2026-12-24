"""Counterexamples to overgeneralizing the successful grid-push theorem."""
from fractions import Fraction
from pathlib import Path


def cell_delta(x, y):
    first = y // 2_000_001 * 2_000_001
    return max(first - x, x - (first + 2_000_000), 0)


def test_distinct_origins_can_drop_a_coincident_pair():
    # Both axis conversions succeed. Opposite origins manufacture a gap.
    r = l = 20_000
    x, y = (r - 19_980)*10**6, (l - 20_000)*10**6
    assert 0 <= x < 2**32 and 0 <= y < 2**32
    assert (r-l)**2 < 64 and cell_delta(x, y) > 8_000_002


def test_clamped_tick_violates_the_error_bound_without_the_guard():
    ideal = -1_000_000
    tick = int(max(ideal + Fraction(1, 2), 0))
    assert tick == 0 and abs(tick-ideal) > Fraction(501, 1000)


def test_real_grid_push_composition_is_checked():
    root = Path(__file__).resolve().parents[1]
    entry = (root/"roundoff/src/Lib.antt").read_text()
    for name in ("CartesianGridGuard", "CartesianGridCover"):
        assert "pub mod " + name in entry
    text = (root/"roundoff/src/CartesianGridCover.antt").read_text()
    for symbol in ("N.shifted_tick", "N.grid_index", "G.from_source", "H.Wanted",
                   "P.one_push", "T.square p < nat 64", "pub contact_push"):
        assert symbol in text
    assert "Coordinate " not in text
