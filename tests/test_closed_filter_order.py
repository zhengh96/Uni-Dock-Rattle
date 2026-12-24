"""Rational controls for ordered admissions in an external Cartesian row."""
from collections import Counter
from fractions import Fraction
from itertools import product
import math
from pathlib import Path
import sys

from scripts.proof_audit import MUTATIONS


def expected(p, sites, row):
    return [j for j in row if
            sum((Fraction(x) - Fraction(y))**2 for x, y in zip(p, sites[j], strict=True)) < 64]


def box(p, sites, row, *, indexed=False, room=None):
    if indexed:
        return row
    out = []
    for j in row:
        if any(y < x - 8.0 or x + 8.0 < y for x, y in zip(p, sites[j], strict=True)):
            continue
        if room == len(out):
            return row
        out.append(j)
    return out


def test_unsorted_row_has_repeated_indices_equal_sites_far_corner_and_exclusion():
    origin = (0., 0., 0.)
    sites = [origin, (7., 7., 0.), origin, (9., 0., 0.)]
    row = [2, 3, 0, 1, 0]
    accepted = expected(origin, sites, row)
    assert accepted == [2, 0, 0]
    kept = box(origin, sites, row)
    assert kept == [2, 0, 1, 0] and kept != accepted
    assert expected(origin, sites, kept) == accepted
    for bad in (kept[:-1], kept[::-1], sorted(kept), list(dict.fromkeys(kept)), kept + kept):
        assert expected(origin, sites, bad) != accepted
    assert box(origin, sites, row, indexed=True) == row
    for room in range(len(kept)):
        assert box(origin, sites, row, room=room) == row
        assert expected(origin, sites, kept[:room]) != accepted
    assert box(origin, sites, row, room=len(kept)) == kept


def test_rounded_upper_plane_holds_an_order_sensitive_contact():
    # The tiny ligand displacement makes 8 a genuine contact but rounds its square to 64.
    p = (math.ulp(0.), -0., 0.)
    sites = [(8., 0., 0.), (0., 0., 0.), (8., 0., 0.), (9., 0., 0.)]
    row = [2, 1, 3, 0, 2]
    assert (p[0] - 8.)**2 == 64 and p[0] + 8. == 8.
    assert expected(p, sites, row) == [2, 1, 0, 2]
    assert box(p, sites, row) == [2, 1, 0, 2]
    opened = [j for j in row if sites[j][0] < p[0] + 8.]
    assert expected(p, sites, opened) == [1]


def test_short_lists_cover_exact_boundary_fallback_and_extreme_separations():
    top = sys.float_info.max
    sites = [(0., -0., 0.), (8., 0., 0.), (0., -8., 0.), (-top, top, 0.), (top, top, 0.)]
    for p in (sites[0], (0., -math.ulp(0.), 0.), sites[4]):
        for size in range(4):
            for row in product(range(len(sites)), repeat=size):
                target = expected(p, sites, row)
                for room in (0, 1, None):
                    assert expected(p, sites, box(p, sites, row, room=room)) == target


def test_order_module_and_direct_controls_are_registered():
    root = Path(__file__).parents[1] / "roundoff/src"
    source = (root / "ClosedFilterOrder.antt").read_text()
    assert (root / "Lib.antt").read_text().splitlines().count("pub mod ClosedFilterOrder") == 1
    assert "RowReuse" in source and "I.selected" in source
    for name in ("ordered", "routed", "replayed"):
        assert source.count(f"pub {name} :") == 1
    controls = [(target.rsplit(".", 1)[1], old, new) for mod, target, old, new in MUTATIONS
                if mod == "roundoff" and target.startswith("DockRoundoff.ClosedFilterOrder.")]
    assert Counter(name for name, _, _ in controls) == Counter(mixed=3, fallback=2, tied=1, recorded=1)
    assert len({(old, new) for _, old, new in controls}) == len(controls)
    for target, old, new in controls:
        assert old != new and source.count(old) == 1
        assert source.count(f"pub {target} :") == 1
