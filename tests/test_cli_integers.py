"""Integer syntax at the CPU YAML interface, independent of the Python API."""
from io import StringIO

import pytest
import yaml

from ud2 import cli


def parse(raw):
    return yaml.load(raw, Loader=cli._ConfigLoader)


def test_quoted_alias_reaches_the_numeric_header_as_octal(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "input.yaml"
    config.write_text("""Inputs: {ligand_dms_full: &n '010', receptor_dms_full: test.dms}
Outputs: {dir: out}
Hardware: {ncpu: 1}
Settings: {center_x: *n, center_y: 0, center_z: 0, size_x: 10, size_y: 10, size_z: 10, search_mode: free}
Advanced: {seed: *n, exhaustiveness: *n, mc_steps: *n}
""")
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg) or [])
    assert cli.main([str(config)]) == 0
    cfg, = calls
    packet = StringIO()
    cfg.header(packet, [], [], 0)
    assert packet.getvalue().split()[2] == "8"
    assert (cfg.chains, cfg.steps) == (8, 8)
    assert str(cfg.ligand) == "010" and cfg.grid["center_x"] == 10.
    assert yaml.safe_load(config.read_text())["Advanced"]["seed"] == "010"


@pytest.mark.parametrize("raw,expected", [
    ("010", 8), ("'010'", 8), ("!!str +010", 8), ("'-010'", -8),
    ("'0x8'", 8), ("0Xff", 255), ("-0x80000000", -(2**31)),
    ("'2147483647 '", 2**31-1), ("'000'", 0),
])
def test_integer_fields_use_cpu_syntax(raw, expected):
    fields = {
        "Hardware": ["ncpu"],
        "Advanced": ["exhaustiveness", "mc_steps", "opt_steps", "refine_steps", "num_pose",
                     "rescore_pool", "seed", "rng_period", "ff_minimize_steps", "ff_minimize_mode"],
    }
    for section, keys in fields.items():
        for key in keys:
            result = parse(f"{section}: {{{key}: {raw}}}")[section][key]
            assert type(result) is int and result == expected


@pytest.mark.parametrize("raw", [
    "08", "0b1000", "1_0", "1:00", "' 8'", "2147483648", "-2147483649", "0x80000000",
    "'0o7'", "1.0", "'1e2'", "true", "null", "[]", "{}", "!unknown 8", "'８'",
])
def test_reject_invalid_seed_before_launch(raw, tmp_path, monkeypatch):
    cfg = cli.example_config()
    del cfg["Advanced"]["seed"]
    text = yaml.safe_dump(cfg, sort_keys=False).replace("Advanced:\n", f"Advanced:\n  seed: {raw}\n")
    path = tmp_path / "input.yaml"
    path.write_text(text)
    monkeypatch.setattr(cli, "execute", lambda *args: pytest.fail("invalid seed dispatched"))
    assert cli.main([str(path)]) == 2
