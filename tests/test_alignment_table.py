"""Controls for the signed alignment table and its exact Cartesian domain."""
from decimal import localcontext
import math
from pathlib import Path

import pytest

from bench.check_alignment import word
from bench.check_table import verify, verify_accumulation
from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]


def test_table_probe_and_alignment_bias_use_the_same_contracted_body():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    start = lib.index("pub fn alignment_at(")
    function = lib[start:lib.index("\n}", start) + 2]
    assert lib[:start].endswith("#[total]\n")
    for clause in ("specs.radius squared", "specs.alignment_argument result.0",
                   "Elementary.Near64 (Elementary.exp result.1) result.2",
                   "specs.alignment_energy amplitude result.2"):
        assert function.count(clause) == 1
    assert function[function.index("\n{"):] in render(ROOT)
    assert "alignment_at" in (ROOT / "numeric/src/main.rt").read_text()
    assert "crate::alignment_at(s, a)" in (ROOT / "numeric/src/driver.rs").read_text()
    assert "crate::alignment_at(rr, k * row.strength * weight)" in (
        ROOT / "physics/src/objective.rs").read_text()


@pytest.mark.parametrize("row", [
    (1022., math.ulp(0.), 0., 0., 0., 0., 0.),
    (1022., 0., 0., -math.ulp(0.), 0., 0., 0.),
    (0., 0., 0., 0., 0., 1023., 0.),
    (16385., 0., 0., 16385., 0., 0., 0.),
    (1., 0., 0., 0., 0., 0., 4097.),
])
def test_a_correct_energy_cannot_hide_an_out_of_domain_row(row):
    result = row[6] / 2
    with pytest.raises(ValueError, match="domain"):
        verify([row], str(word(result)))


def test_exact_domain_includes_the_endpoint_and_cancellation():
    with localcontext() as ctx:
        ctx.prec = 100
        assert verify([(1022., 0., 0., 0., 0., 0., 4096.)], str(word(4096.)))[0] == 0
        rows = [(16384., 0., 0., 16383., 0., 0., a) for a in (-4096., 4096.)]
        assert verify(rows, str(word(0.)))[0] == 0


def test_check_keeps_the_probe_row_limit():
    with pytest.raises(ValueError, match="255"):
        verify([(0.,)*7]*256, str(word(0.)))


@pytest.mark.parametrize("row", [(0.,)*6, (0.,)*8, (0.,)*6 + (math.inf,), (math.nan,) + (0.,)*6])
def test_invalid_radial_rows_are_rejected(row):
    with pytest.raises(ValueError):
        verify([row], str(word(0.)))


def test_ordered_replay_rejects_compensated_or_reordered_totals():
    tiny = 2. ** -46
    terms = [2048., -2048., tiny]
    verify_accumulation(terms, str(word(tiny)))
    with pytest.raises(ValueError, match="ordered addition"):
        verify_accumulation(terms, str(word(tiny + 1.e-10)))
    with pytest.raises(ValueError, match="ordered addition"):
        verify_accumulation([2048., tiny, -2048.], str(word(tiny)))


def test_reduction_budget_includes_each_addition_even_if_the_terms_cancel():
    with pytest.raises(ValueError, match="budget"):
        verify_accumulation([4096., -4096.]*128, str(word(0.)))
