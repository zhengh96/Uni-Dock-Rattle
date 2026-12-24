"""A generated CPU configuration must expose the search budget and name both DMS inputs."""

from pathlib import Path
import subprocess
import sys

import yaml

from ud2.config import resolve


CLI = Path(__file__).resolve().parents[1] / "bin/ud2"


def test_template_round_trip(tmp_path):
    def dump(*args):
        return subprocess.run([sys.executable, CLI, "--dump_config", *args], cwd=tmp_path,
                              text=True, capture_output=True, timeout=15, check=True)

    dump()
    named = tmp_path / "non default.yaml"
    dump(named)
    assert named.read_bytes() == (tmp_path / "default.yaml").read_bytes()
    settings = yaml.safe_load(named.read_text())
    cfg = resolve(settings)
    assert cfg.ligand.suffix == cfg.receptor.suffix == ".dms"
    assert not cfg.selected and cfg.ligand != cfg.receptor
    assert settings["Settings"]["search_mode"] == "free"
    assert (cfg.seed, cfg.chains, cfg.steps, cfg.local, cfg.refine) == (1234567, 512, 40, -1, 5)
    assert (cfg.randomize, cfg.use_ranges, cfg.fixed, cfg.angular) == (True, False, False, True)
    assert (cfg.rmsd, cfg.count, cfg.energy_range) == (1., 10, 10.)
    assert cfg.grid == dict(center_x=-22.3, center_y=1., center_z=27.3, size_x=30., size_y=30., size_z=30.)
    assert not (tmp_path / "ud.log").exists()
    assert not (tmp_path / cfg.output).exists()


def test_template_write_error_reports_the_path(tmp_path):
    bad = tmp_path / "absent" / "out.yaml"
    error = subprocess.run([sys.executable, CLI, "--dump_config", bad], cwd=tmp_path,
                           text=True, capture_output=True, timeout=15)
    assert error.returncode != 0
    assert str(bad) in error.stderr
    assert "Traceback" not in error.stderr
    assert not bad.exists()
