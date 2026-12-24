"""Scale-sensitive error for a squared normal in the dihedral test."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def test_near_guard_normals_include_accumulation_and_component_rounding():
    threshold = Q(1e-16)
    relative, floor = Q(1, 2**15), Q(1, 2**69)
    decided = set()
    # Treat the component error independently of how the cross product arose.
    for a in (0., 5.9e-9, 6e-9, 6.1e-9):
        stored = (0., a, 8e-9)
        s = Q(sum(t*t for t in stored))
        for errors in product((-1, 0, 1), repeat=3):
            q = sum((Q(t) + Q(e, 2**44))**2 for t, e in zip(stored, errors))
            assert abs(q-s) <= relative*q + floor
            if s < threshold - relative*threshold - floor:
                assert q < threshold
                decided.add("low")
            elif threshold + relative*threshold + floor <= s:
                assert q >= threshold
                decided.add("high")
            else:
                decided.add("both")
    assert decided == {"low", "both", "high"}


def test_normal_square_includes_multiplication_and_both_additions():
    src = Path("roundoff/src")
    assert "pub mod DihedralNorm" in (src / "Lib.antt").read_text().splitlines()
    code = (src / "DihedralNorm.antt").read_text()
    for term in ("pub component :", "pub norm :", "pub separate :", "spatial ",
                 "Normal ", "add_good ", "mul_good ", "bit 15", "bit 69"):
        assert term in code
    assert sum(".DihedralNorm." in v[1] for v in MUTATIONS) >= 4
