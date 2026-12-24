"""Reject a silent change in any charged input, score stream or output structure."""
from pathlib import Path

import pytest

from bench import charge_panel as panel
from ud2.config import resolve


def test_nonzero_weights_reach_all_three_stages():
    grid = {f"{key}_{axis}": 1. for axis in "xyz" for key in ("center", "size")}
    ordinary = panel.settings(Path("data"), False, grid=grid)
    active = panel.settings(Path("data"), True, grid=grid)
    assert resolve(ordinary).weights == ({}, {}, {})
    assert resolve(active).weights == ({"elec": .21, "elec_charged_scale": .65},) * 3
    for name in ("score_weights", "rescore_weights", "affinity_weights"):
        del active["Settings"][name]
    assert ordinary == active


def entry(i):
    return dict(request=panel.REQUESTS["1G9V"][i], response=str(i)*64,
                sdf={"out/ligand.sdf": str(3+i)*64}, wall_ns=4)


def test_comparison_allows_time_variation_only():
    trial = [entry(0), entry(1)]
    panel.check("1G9V", trial, [x | {"wall_ns": 8} for x in trial])
    for i in (0, 1):
        for field in ("request", "response", "sdf"):
            new = [entry(0), entry(1)]
            new[i][field] = trial[1-i][field]
            with pytest.raises(ValueError):
                panel.check("1G9V", trial, new)
    for field in ("request", "response", "sdf"):
        both = [entry(0), entry(1)]
        both[1][field] = both[0][field]
        with pytest.raises(ValueError):
            panel.check("1G9V", both, both)
    with pytest.raises(ValueError):
        panel.check("1S19", trial, trial)
    with pytest.raises(ValueError):
        panel.check("1G9V", trial[:1], trial[:1])
