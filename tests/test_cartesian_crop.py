"""Synthetic rational counterexamples for retaining all prepared contacts."""
from fractions import Fraction as Q
from math import nextafter, inf
from pathlib import Path


def _near(a, b):
    return sum((Q(x) - Q(y))**2 for x, y in zip(a, b, strict=True)) < 64


def _clear(lo, hi, gap, y):
    y, left, right = Q(y), Q(lo) - 8, Q(hi) + 8
    return (y <= left-gap or left <= y) and (y <= right or right+gap <= y)


def _axis(low, high, y):
    return low - 8.0 <= y <= high + 8.0


def test_centroid_and_empty_band_are_distinct_checks():
    ligand = ((2, 0, 0), (-2, 0, 0))
    assert sum(x for x, _, _ in ligand) == 0
    for sign in (1, -1):
        x = (2 * sign, 0, 0)
        # Width one permits the extra angstrom of reach only with a clear band.
        for y, near, clear, kept in ((9.0, True, True, True),
                                      (9.5, True, False, False),
                                      (10.0, False, True, False)):
            assert _near(x, (y * sign, 0, 0)) == near
            assert _clear(-1, 1, 1, sign * y) == clear
            assert _axis(-1, 1, sign * y) == kept


def test_empty_screen_mutation_has_an_actual_countermodel():
    # Same nonzero entry, same ligand, same represented coordinates in both scans.
    xs = [(2, (9.5, 0, 0))]
    x = (2, 0, 0)
    assert all(_clear(-1, 1, 1, y[0]) for k, y in xs[:0] if k)
    assert not all(_clear(-1, 1, 1, y[0]) for k, y in xs if k)
    full = [j for j, (k, y) in enumerate(xs) if k and _near(x, y)]
    assert full == [0]
    assert [j for j in full if _axis(-1, 1, xs[j][1][0])] == []
    path = Path(__file__).resolve().parents[1]/"roundoff/src/CartesianCrop.antt"
    assert "pub empty_screen_refuted :" in path.read_text()


def test_displacement_allowance_cannot_be_ignored():
    x = nextafter(1.0, inf)
    y = nextafter(9.0, inf)
    # The ligand moves one receptor-plane step plus one ligand step.
    # One receptor-plane step alone would make the separation exactly 8.
    x += 2**-49
    assert Q(x) - 1 > Q(y) - 9
    assert _near((x, 0, 0), (y, 0, 0)) and not _axis(-1, 1, y)
    assert _clear(-1, 1, 0, y)


def test_inward_rounding_and_strict_boundary():
    b = 2**-51
    assert Q(b) + 8 > Q(8.0 + b) == 8
    assert -Q(b) - 8 < Q(-8.0 - b) == -8
    for sign in (1, -1):
        x, y = sign * b, sign * 8.0
        assert _near((x, 0, 0), (y, 0, 0))
        assert _axis(-b, b, y)
        assert not (-b - 8.0 < y < b + 8.0)
        assert not _near((0, 0, 0), (y, 0, 0))
        assert not _near((x, 0, 0), (nextafter(y, sign * inf), 0, 0))


def test_masked_positions_and_coincident_receptors_stay_in_source_order():
    receptor = [(2, 9.0), (0, 9.0), (5, 10.0), (4, 9.0), (3, -9.0)]
    full = [(j, y) for j, (k, y) in enumerate(receptor) if k]
    assert all(_clear(-1, 1, 1, y) for _, y in full)
    crop = [p for p in full if _axis(-1, 1, p[1])]
    assert [j for j, _ in full] != [j for j, _ in crop]
    for r in (full, crop):
        assert [j for j, y in r if _near((2, 0, 0), (y, 0, 0))] == [0, 3]


def test_conditional_proof_and_targeted_variants_are_present():
    from scripts.proof_audit import MUTATIONS as registered

    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    module = (root / "CartesianCrop.antt").read_text()
    assert (root / "Lib.antt").read_text().splitlines().count("pub mod CartesianCrop") == 1
    assert [trial for trial in registered if trial[1].startswith("DockRoundoff.CartesianCrop.")] == list(MUTATIONS)
    for name in ("retained", "uncropped", "observed", "inward", "escape", "nonempty"):
        assert f"pub {name} :" in module
    for _, theorem, old, new in MUTATIONS:
        assert old != new and module.count(old) == 1
        assert f"pub {theorem.split('.')[-1]} :" in module


MUTATIONS = (
    ("roundoff", "DockRoundoff.CartesianCrop.extent",
     "s.target + s.reach + s.drift ≤ val h + s.gap", "s.target + s.reach ≤ val h + s.gap"),
    ("roundoff", "DockRoundoff.CartesianCrop.retained",
     "→ P.inside p y ≡ true", "→ P.inside p y ≡ false"),
    ("roundoff", "DockRoundoff.CartesianCrop.uncropped",
     "→ Screen p s xs →", "→ Screen p s [] →"),
    ("roundoff", "DockRoundoff.CartesianCrop.inward",
     "N.pocket_axis minus plus eight true", "N.pocket_axis minus plus eight false"),
    ("roundoff", "DockRoundoff.CartesianCrop.escape",
     "N.pocket_axis low high lost false", "N.pocket_axis low high lost true"),
    ("roundoff", "DockRoundoff.CartesianCrop.nonempty",
     "≡ [ (0, 0), (0, 3) ]", "≡ [ (0, 3), (0, 0) ]"),
)
