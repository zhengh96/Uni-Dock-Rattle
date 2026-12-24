import os
from pathlib import Path

import pytest

from bench import check_twist_projection
from bench.check_alignment import word


def test_wall_rejects_projected_sign_flip():
    def line(slope):
        step = 5. * 2.**-18
        return " ".join(str(word(x)) for x in (5. - step, 5., 5. + step, slope))

    assert check_twist_projection.result(line(5.), True)["projected"] == 5.
    for wrong in (-5., 0., float("nan")):
        with pytest.raises(ValueError):
            check_twist_projection.result(line(wrong), True)


@pytest.mark.parametrize("center,slope", [
    (0., 0.),  # empty response
    (5., 5.),  # repeated wall
    (7.039783025931039, 5.),  # right energy, missing internal derivative
    (5., 5.086782807130071),  # wrong energy, right derivative
])
def test_default_rejects_self_consistent_wrong_answers(center, slope):
    h = 2.**-18
    line = " ".join(str(word(x)) for x in (center-h*slope, center, center+h*slope, slope))
    with pytest.raises(ValueError):
        check_twist_projection.result(line, False)


def test_native_moving_axis():
    if "PROJECTION_PROBE" not in os.environ:
        pytest.skip("requires the Rattle projection probe")
    assert set(check_twist_projection.validate(Path(os.environ["PROJECTION_PROBE"]))) == {"wall", "default"}
