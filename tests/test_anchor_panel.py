"""Isolate malformed, missing and misreported values in the Astex numerical regression."""
import math

import pytest

from bench.anchor_panel import evaluate, poses, with_anchor


def test_inject_one_anchor_only_into_an_unbiased_plain_request():
    head = "DOCK3 1 1234567 64 20 24 5 1 0 1.0 5.0 10 10 0 0.0 0.3 no 30.0 3.0 1.0 0 0 0 0 0"
    raw = head + "\nRD3 fixture\n0 0\n0\n"
    new = with_anchor(raw, (1., 2., 3.), -1., 4.)
    assert new == head.replace("0.3 no", "1.0 pos") + "\nRD3 fixture\n1 0\n0 1.0 2.0 3.0 -1.0 4.0\n0\n"
    with pytest.raises(ValueError):
        with_anchor(new, (0., 0., 0.), 1., 1.)


def test_real_energy_and_omitted_bias():
    p = (0., 0., 0.)
    assert evaluate([(p, math.exp(-4.))], (0., 2.**512, 0.), 1., 2.**1022)["count"] == 1
    with pytest.raises(ValueError, match="reported bias"):
        evaluate([(p, 0.)], (0., 2.**512, 0.), 1., 2.**1022)
    with pytest.raises(ValueError, match="inactive"):
        evaluate([(p, 0.)], p, 0., 1.)


def test_rank_uses_bias_and_checks_every_pose():
    def pose(energy, bias):
        row = " ".join(map(str, [energy] + [0]*17 + [1, 0, bias]))
        return row + "\n1 2 3\n0 0 0 0 0\nnone\n"
    first, second = pose(2., -3.), pose(0., 0.)
    header = "poses 0 2\n"
    assert poses(header + first + second, 1, 1) == [((1., 2., 3.), -3.), ((1., 2., 3.), 0.)]
    for invalid in (first, second+first, first+second+first, first+second.replace("1 2 3", "1 nan 3")):
        with pytest.raises(ValueError):
            poses(header + invalid, 1, 1)
