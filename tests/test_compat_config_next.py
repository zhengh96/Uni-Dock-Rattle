"""Real-valued options in the CPU YAML dispatcher, checked against bd2c5a8."""

from pathlib import Path

import pytest

from ud2 import cli


@pytest.fixture
def parse(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg) or [])

    def run(x="0", settings="", extra="", *, reject=False):
        Path("input.yaml").write_text(f"""Inputs: {{ligand_dms_full: lig, receptor_dms_full: rec}}
Outputs: {{dir: poses}}
Settings:
  center_x: {x}
  center_y: 0
  center_z: 0
  size_x: 30
  size_y: 30
  size_z: 30
  {settings}
{extra}
""")
        status = cli.main(["input.yaml"])
        if reject:
            assert status == 2 and not calls
            return
        assert status == 0 and len(calls) == 1
        return calls.pop()

    return run


@pytest.mark.parametrize("token", [
    "0x10", "0b10", "1_2", "'1_2'", "1:20", "1:20.25", "' 1.0'",
    "'١٢'", "'2\u00a0'", "'0x10'", "!!float 1_2",
])
def test_upstream_rejects_center_spelling(parse, token):
    parse(token, reject=True)


@pytest.mark.parametrize("token, expected", [
    ("-0", -0.0), ("+010", 10.), ("'010'", 10.), ("'2.5 '", 2.5),
    ("-1.e+1", -10.), ("1E+1", 10.), ("+.5", .5), ("!!int 010", 10.), ("!!bool 3.5", 3.5),
])
def test_upstream_reads_center_and_weight_as_decimal(parse, token, expected):
    cfg = parse(token, settings=f"score_weights: {{gauss1: {token}}}")
    assert cfg.grid["center_x"].hex() == expected.hex()
    assert cfg.weights[0]["gauss1"].hex() == expected.hex()


@pytest.mark.parametrize("settings, extra", [
    ("inner_box: 0b10", ""),
    ("score_weights: {gauss1: 0x10}", ""),
    ("rescore_weights: {intra: '1_0'}", ""),
    ("affinity_weights: {hbond: 1:10}", ""),
    ("", "Advanced: {rmsd_limit: 1_0}"),
    ("", "Advanced: {energy_range: 1:10}"),
    ("", "Advanced: {bias_k: 0b10}\nbias: {k: 1.0}"),
    ("", "bias: {k: 0x10}"),
    ("", "bias: {ring: {d0: ' 1.0'}}"),
])
def test_real_options_reject_before_dispatch(parse, settings, extra):
    parse(settings=settings, extra=extra, reject=True)


def test_shared_scalar_keeps_field_specific_meaning(parse):
    cfg = parse("&n 010", "affinity_weights: {intra: *n}", "Advanced: {seed: *n}")
    assert (cfg.grid["center_x"], cfg.weights[2]["intra"], cfg.seed) == (10., 10., 8)
