from fractions import Fraction as Q
import math
import sys

import pytest

from bench import cut_energy as cut


def axis(z, h=1.):
    return ((0., 1., 0.), (0., 0., 0.), (1., 0., 0.), (1., -h, z))


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("kind", (0, 1))
def test_drop_between_adjacent_words(side, kind):
    z = 2.**-26
    tau = math.nextafter(z, 0.)
    assert float(Q(z) - Q(z)**3/3) == tau
    result = cut.estimate(axis(side*z), tau, kind, 1.)
    assert result.status == "active" and result.energy > 0
    lo, hi = result.rise
    # atan(z) lies between its cubic and quintic partial sums.
    assert Q(z) - Q(z)**3/3 - Q(tau) < lo <= hi < Q(z) - Q(z)**3/3 + Q(z)**5/5 - Q(tau)
    assert (hi - lo) * 2**80 <= lo
    assert float(lo) == float(hi) == result.word > 0
    assert cut.estimate(axis(side*z), z, kind, 1.).status == "flat"


def test_zero_rise_word_cannot_always_be_sent_to_the_ramp():
    tiny = math.ulp(0.)
    got = cut.estimate(axis(tiny, .75), tiny, 0, 2.**24)
    assert got.slice == "ideal" and got.status == "active"
    assert got.rise[0] > 0 and got.word == 0 and got.ramp == 0
    assert got.energy > 0
    assert cut.estimate(axis(tiny, .75), tiny, 0, 1.).energy == 0
    assert cut.estimate(axis(tiny), tiny, 0, 1.).status == "flat"
    assert cut.estimate(axis(0.), tiny, 0, 1.).status == "flat"


def test_work_cap_is_not_a_zero_result():
    z = 2.**-26
    d = cut.estimate(axis(z), math.nextafter(z, 0.), 0, 1., terms=1)
    assert d.status == "unresolved" and d.energy is None and d.word is None
    for bad in (0, 9, True):
        with pytest.raises(ValueError):
            cut.estimate(axis(z), z, 0, 1., terms=bad)


def test_zero_share_does_not_disable_a_true_branch_and_skip_is_separate():
    z = 2.**-26
    got = cut.estimate(axis(z), z/2, 1, 0.)
    assert got.status == "active" and got.word > 0 and got.energy == 0
    points = ((0., 2.**-27, 0.), *axis(.5, 2.**25)[1:])
    got = cut.estimate(points, math.nextafter(z, 0.), 0, 1.)
    assert got.status == "active" and got.slice == "skip" and got.energy == 0


def test_root_and_binary64_rounding_boundaries():
    for x in (Q(0), Q(1, 2**4279), Q(1, 3), Q(1)):
        lo, hi = cut.root(x)
        assert lo * lo <= x <= hi * hi
        assert (hi - lo) * 2**115 <= lo
    half_tiny = Q(1, 2**1075)
    assert cut.rounded(half_tiny, half_tiny) == 0
    assert cut.rounded(3*half_tiny, 3*half_tiny) == 2*math.ulp(0.)
    assert cut.rounded(half_tiny, 2*half_tiny) is None


def test_outside_and_invalid_inputs():
    assert cut.estimate(axis(2.**-19), 2.**-20, 1, sys.float_info.max).status == "active"
    for pts in (axis(2.**-18), axis(0., 0.), axis(2.**-24, -1.)):
        got = cut.estimate(pts, 2.**-25, 1, 1.)
        assert got.status == "outside" and got.energy is None
    for args in ((math.inf, 0, 1.), (0., 0, 1.), (math.pi/3, 1, 1.), (.1, True, 1.),
                 (1., 2, 1.), (.1, 0, -1.), (.1, 1, math.nan)):
        with pytest.raises(ValueError):
            cut.estimate(axis(0.), *args)


def test_wrong_manifest_digest_rejected_before_scoring(tmp_path):
    (tmp_path / "expected.json").write_text("{}")
    with pytest.raises(ValueError, match="digest"):
        cut.review(tmp_path)
