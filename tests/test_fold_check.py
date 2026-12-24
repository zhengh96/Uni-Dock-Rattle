"""Synthetic signed-cut controls, independent of the private CUT01 replay."""
from fractions import Fraction as Q
import math

import pytest

from bench import fold_check as f

P = math.pi
U = math.ulp(P)


def test_rational_pi_bracket_resolves_tail_but_does_not_round_up_pi():
    lo, hi = f.PI
    assert Q(P) < lo < hi < Q(P) + Q(U)/2
    assert hi - lo < Q(1, 2**160)
    assert float(lo - Q(P)).hex() == float(hi - Q(P)).hex() == "0x1.1a62633145c07p-53"


@pytest.mark.parametrize("kind", [0, 1])
@pytest.mark.parametrize("s", [-1, 1])
def test_stored_pi_word_and_both_adjacent_words(s, kind):
    for x in (P - U, P, P + U):
        phi = s*x
        want = f.ideal(kind, f.offset(phi), 0.)
        assert want[0] > 0
        assert f.sign(want[1]) == (-s if x <= P else s)
        split = f.model("split", kind, phi, 0.)
        assert split == pytest.approx(want, abs=0., rel=5e-16)
        centered = f.model("center", kind, phi, 0.)
        if x == P:
            assert centered == (0., 0.)
            assert f.sign(f.model("original", kind, phi, 0.)[1]) == (s if kind else 0)
        else:
            assert f.sign(centered[1]) == f.sign(want[1])


@pytest.mark.parametrize("kind", [0, 1])
@pytest.mark.parametrize("s", [-1, 1])
def test_tolerance_is_a_profile_parameter_not_a_numerical_epsilon(s, kind):
    phi = s*(P - .25)
    lo, hi = math.nextafter(.25, 0.), math.nextafter(.25, math.inf)
    assert f.sign(f.model("center", kind, phi, lo)[1]) == -s
    assert f.model("center", kind, phi, .25) == f.model("center", kind, phi, hi) == (0., 0.)
    assert f.sign(f.ideal(kind, f.offset(phi), hi)[1]) == -s
    assert f.ideal(kind, (Q(s, 4), Q(s, 4)), .25) == (0., 0.)
    maximum = math.nextafter(P/(kind + 2), 0.)
    for method in f.METHODS:
        assert f.model(method, kind, phi, maximum) == (0., 0.)
        with pytest.raises(ValueError):
            f.model(method, kind, phi, P/(kind + 2))


def test_refuse_unresolved_sign_or_tolerance():
    for interval, tol in [((-Q(1, 100), Q(1, 100)), 0.), ((Q(1, 5), Q(1, 3)), .25)]:
        with pytest.raises(ValueError):
            f.ideal(1, interval, tol)


@pytest.mark.parametrize("kind", [0, 1])
def test_same_words_hide_both_nonzero_signs_and_a_tip(kind):
    cases = [f.geometry(f.D, s, f.D/2) for s in (1, -1)] + [f.geometry(0., 1, 0.)]
    assert [r["rounded"] for r in cases] == [[(-2.).hex(), (0.).hex()]] * 3
    assert [f.sign(f.ideal(kind, r["offset"], 0.)[1]) for r in cases] == [1, -1, 0]
    assert all(r["phi"] == P for r in cases)
    assert f.sign(f.model("split", kind, P, 0.)[1]) == -1
    assert f.model("center", kind, P, 0.) == (0., 0.)


def test_new_reversal_is_not_an_improvement_on_every_return():
    g = f.geometry(f.D, 1, f.D/2)
    assert g["exact"][1] == -Q(1, 2**53) + Q(1, 2**105)
    want = f.ideal(1, g["offset"], 0.)[1]
    labels = {m: f.compare(f.model(m, 1, g["phi"], 0.)[1], want) for m in f.METHODS}
    assert labels == {"original": "same", "center": "missing", "split": "reversed"}


@pytest.mark.parametrize("phi", [0., math.nan, math.inf, 4.])
def test_reject_angles_outside_study(phi):
    with pytest.raises(ValueError):
        f.model("split", 0, phi, 0.)


def test_reject_other_summary(tmp_path):
    x = tmp_path / "summary.json"
    x.write_text("{}")
    with pytest.raises(ValueError, match="digest"):
        f.study(x)


@pytest.mark.parametrize("s", [-1, 1])
def test_circular_uncertainty_does_not_create_a_flat_band(s):
    # A stored ±P is interior as a real number, but its half-ulp ball
    # includes smooth angles on both sides of the cut as well as the cut.
    assert f.guard(s*P, 0., 0.) == -s
    assert f.guard(s*P, U/2, 0.) is None
    assert f.guard(s*P, U/2, U) == 0
    assert f.guard(s*(P - U), U/2, 0.) == -s
    assert f.guard(s*(P - U), U/2, U) is None
    assert f.guard(s*(P - .25), 0., .25) == -s
    assert f.guard(s*(P - .25), U, .25) is None
    with pytest.raises(ValueError):
        f.guard(s*P, -U, 0.)


def test_compensation_before_tolerance_can_still_hide_a_strict_excess():
    phi = P - .25
    tol = float.fromhex("0x1.0000000000002p-2")
    assert f.guard(phi, 0., tol) == -1
    assert f.ideal(1, f.offset(phi), tol)[1] < -1.25
    assert f.model("split", 1, phi, tol) == (0., 0.)


def test_synthetic_cut_replay_checks_reported_sign_not_just_the_energy():
    params = (0., 1, 0., 1)
    row = dict(d=0., s=1, t=0., kind=1, exact=["-2", "0", "-1/2"],
               reconstructed=[(-2.).hex(), (0.).hex()], energy=0., gradient=0.,
               observed=[0.]*13)
    report = f.replay(row, params)
    assert report["guard"] is None
    assert Q(report["angular_error_bound"]) >= f.PI[1] - Q(P)
    assert report["native"]["sign"] == "same"
    assert report["reconstruction"]["sign"] == "spurious"
    row["reconstructed"][1] = (-0.).hex()
    with pytest.raises(ValueError):
        f.replay(row, params)
