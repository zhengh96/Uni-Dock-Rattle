"""Independent limits for the angular on-minus-off Cartesian response."""
import math

import pytest


def test_collinear_control_and_rounded_endpoint():
    from bench.angle_response import reference

    forward = (1., 0., 0.)
    backward = (-1., 0., 0.)
    assert reference(3.375, forward) == (0.,) * 7
    for distance in (3.5, math.nextafter(3.5, math.inf)):
        assert reference(distance, backward) == (0.,) * 7
    delta = reference(3.375, backward)
    assert delta[0] == .767 * (.125 / .7)
    assert delta[1] == .767 / .7
    assert delta[2:] == (0.,) * 5


def test_nonradial_writeback_is_visible_and_changes_under_rotation():
    from bench.angle_response import reference, compare

    a = reference(3.375, (1., 1., 0.))
    b = reference(3.375, (1., 0., -1.))
    assert abs(a[5]) > .01
    assert b == (a[0], a[1], 0., -a[2], a[4], 0., -a[5])
    for slot in (0, 1, 4, 5):
        broken = list(a)
        broken[slot] = 0.
        with pytest.raises(ValueError, match="angular response"):
            compare(broken, a)
