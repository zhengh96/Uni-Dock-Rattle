"""Distinguish an optional inner box from a positive centroid population."""

from fractions import Fraction
from itertools import product
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def inner_axis(enabled, sites):
    """Exact one-axis reference on [-1,1], excluding all other contributions."""
    active = {i: x for i, (kind, x) in enumerate(sites) if kind != 0}
    if not enabled or not active:
        return None, 0, [0] * len(sites)
    center = Fraction(sum(active.values()), len(active))
    outside = center - min(1, max(-1, center))
    slope = 10 * ((outside > 0) - (outside < 0))
    share = Fraction(slope, len(active))
    return list(active), 10 * abs(outside), [share if i in active else 0 for i in range(len(sites))]


def test_omitting_the_only_inner_call_loses_both_terms():
    site = [(2, 2)]
    assert inner_axis(False, site) == (None, 0, [0])
    assert inner_axis(True, site) == ([0], 10, [10])
    # A result-only check misses an extra zero-cost call on the boundary.
    assert inner_axis(True, [(2, 1)]) == ([0], 0, [0])
    assert inner_axis(True, [(0, 2)]) == (None, 0, [0])


def test_mask_is_not_a_packed_prefix_or_a_set_of_coordinates():
    assert inner_axis(True, [(0, 3), (2, -2), (0, 3), (7, -2)]) == (
        [1, 3], 10, [0, -5, 0, -5]
    )
    for size in range(5):
        for kinds in product((0, 1, 7), repeat=size):
            sites = [(kind, 2) for kind in kinds]
            n = size - kinds.count(0)
            for enabled in (False, True):
                call, energy, gradient = inner_axis(enabled, sites)
                if enabled and n:
                    assert len(call) == n
                    assert sum(gradient) == energy == 10
                    assert [i for i, g in enumerate(gradient) if g] == call
                else:
                    assert (call, energy, gradient) == (None, 0, [0] * size)


def test_exact_count_cast_has_a_boundary():
    assert int(float(2**53)) == 2**53
    assert int(float(2**53 + 1)) == 2**53


def test_dispatch_uses_host_count_and_checks_the_separate_scatter():
    source = (ROOT / "roundoff/src/InnerDispatch.antt").read_text()
    for theorem in ("population", "plain", "centered", "route", "singleton", "sparse", "masked"):
        assert f"pub {theorem} " in source
    assert "of_int_exact" in source
    assert "I.indices 0 (Mask.mask sites)" in source
    assert "N.Receipt" in source
    assert "Y.run" in source
