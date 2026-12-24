"""The YAML reader converts a scalar according to the CPU option using it."""
from pathlib import Path

import pytest
import yaml

from ud2 import cli
from ud2.protocol import pocket_bounds


@pytest.fixture
def dispatch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg) or [])

    def parse(value, *, bad=False):
        Path("in.yml").write_text(f"""Inputs:
  ligand_dms_full: &x {value}
  receptor_dms_full: rec.dms
Outputs: {{dir: out}}
Settings:
  center_x: *x
  center_y: -010
  center_z: +021
  size_x: 022
  size_y: 024
  size_z: 026
  inner_box: 016
  score_weights: {{gauss1: *x}}
  rescore_weights: {{repulsion: 012}}
  affinity_weights: {{intra: -012}}
Advanced:
  seed: 010
  rmsd_limit: 011
  energy_range: 015
  bias_k: 014
bias: {{type: pos, ring: {{k: 030, s: 013, d0: 017}}}}
""")
        status = cli.main(["in.yml"])
        if bad:
            assert status != 0 and calls == []
            return
        assert status == 0
        return calls.pop()

    return parse


def test_padded_box_dimensions_use_decimal_real_values(dispatch):
    cfg = dispatch("010")
    assert pocket_bounds(cfg.grid) == ([-1., -22., 8.], [21., 2., 34.])
    assert cfg.inner == 16.


def test_score_sets_search_window_and_bias_are_real(dispatch):
    cfg = dispatch("010")
    assert cfg.weights == ({"gauss1": 10.}, {"repulsion": 12.}, {"intra": -12.})
    assert (cfg.rmsd, cfg.energy_range, cfg.bias_k, cfg.ring) == (11., 15., 14., (30., 13., 17.))


def test_one_alias_has_three_different_meanings():
    text = """Inputs: {ligand_dms_full: &x 010}
Advanced: {seed: *x}
Settings: {center_x: *x, rescore_weights: {elec: *x}}
"""
    options = yaml.load(text, Loader=cli._ConfigLoader)
    assert options["Inputs"]["ligand_dms_full"] == "010"
    assert options["Advanced"]["seed"] == 8
    assert float(options["Settings"]["center_x"]) == 10.
    assert float(options["Settings"]["rescore_weights"]["elec"]) == 10.
    assert yaml.safe_load(text)["Settings"]["center_x"] == 8


@pytest.mark.parametrize("token", ["10", "10.0", "010.0", "'010'", "!!int 010", "1e1", "010"])
def test_equivalent_decimal_spellings(dispatch, token):
    assert dispatch(token).grid["center_x"] == 10.


@pytest.mark.parametrize("token", ["true", "null", ".nan", ".inf", "!!python/name:os.system ''"])
def test_real_loader_does_not_enable_invalid_inputs(dispatch, token):
    dispatch(token, bad=True)
