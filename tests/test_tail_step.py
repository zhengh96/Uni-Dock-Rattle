"""Independent controls for the sign-to-height handoff."""
from fractions import Fraction as F
import math

import pytest

from bench.tail_step import expectation, roster, scalar, validate_limb


def test_sign_and_height_are_distinct_certificates():
    results = {case.name: expectation(case) for case in roster()}
    assert len(results) == len(roster())
    assert {r.sign for r in results.values()} >= set(range(1, 9))
    assert {r.success for r in results.values()} >= set(range(1, 9))
    assert results["odd-zero"].sign == 1
    assert results["odd-zero"].path[0].residual == 0
    assert results["odd-zero"].success is None
    upper = results["even-zero"]
    assert upper.sign == 2 and upper.path[1].residual == 0 and not upper.active
    assert results["local"].sign == 3
    delayed = results["delayed"]
    assert delayed.sign == 1 and delayed.success == 2
    assert results["sign-cap"].active is None
    assert results["height-cap"].active and results["height-cap"].success is None
    assert results["subnormal"].success == 1
    assert results["large"].success == 1


def test_exact_guard_rejects_equality_then_reuses_the_next_residual():
    w = 2.**-62
    low, tie, high = (expectation(scalar(x)) for x in
                      (math.nextafter(w, 0.), w, math.nextafter(w, math.inf)))
    assert [r.sign for r in (low, tie, high)] == [1, 1, 1]
    assert [r.success for r in (low, tie, high)] == [2, 2, 1]
    a, b = tie.path[:2]
    assert 12*a.residual == 2**64*a.omitted
    assert b.residual == 12*a.residual + a.omitted
    assert 30*b.residual > 2**64*b.omitted


def test_one_limb_shift_proves_a_false_error_budget_on_a_local_frame():
    # W=(3 tau/2)^2, V=1. Compare the scaled first polynomial with
    # the third lower bound to avoid any transcendental evaluation.
    tau = F(1, 2**21)
    z = 2*tau
    w = (3*tau/2)**2
    s = 1+w
    r1 = 4*w-z*z*s
    assert 2**32*z**4*s < 12*r1 < 2**64*z**4*s
    f3 = 2*w+s*(-z*z/2+z**4/24-z**6/720)
    assert 2**64*(2*f3-r1) > r1
    c = next(c for c in roster() if c.name == "delayed")
    assert expectation(c).path[0].residual == r1


def test_balanced_digits_include_sign_and_scale():
    value = -1 + F(1, 2**64)
    validate_limb("r -2 -1 1 0 -1", "r", value)
    for broken in ("r -1 -1 1 0 -1", "r -2 1 1 0 -1", "r -2 -1 1 0 1",
                   "r -2 0 1 0 -1 0", "r -2 -1 1 4294967296 -2"):
        with pytest.raises(ValueError):
            validate_limb(broken, "r", value)


def test_no_invented_acceptance_or_skipped_integer_state():
    from bench.tail_step import check_trace
    for name in ("local", "height-cap", "sign-cap"):
        case = next(c for c in roster() if c.name == name)
        for wrong in ("", "accept 1", "end active 0 0", "sign 2"):
            with pytest.raises(ValueError, match=name):
                check_trace([case], wrong)


def test_observer_refuses_a_changed_angle_source(tmp_path):
    from bench.tail_step import examine
    source = tmp_path/"angle.rs"
    source.write_text("// unpinned version")
    with pytest.raises(ValueError, match="source digest"):
        examine(source, tmp_path/"candidate", False)


def test_a_corrupt_trace_is_not_a_successful_mutation():
    from bench.tail_step import rejection
    rejection("shift", "odd-zero: incorrect shifted value")
    for msg in ("odd-zero: incorrect raw value", "delayed: incorrect shifted value", "bad trace"):
        with pytest.raises(ValueError, match="unrelated"):
            rejection("shift", msg)
