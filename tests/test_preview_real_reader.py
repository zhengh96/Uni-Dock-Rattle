"""Synthetic paired search records. No engine or data download is required."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

from scripts import preview_real_reader as reader, preview_user
from tests.test_preview_user import pair, pin, poses


def response(*, decomp=False):
    # Fixed numbers from the synthetic two-atom test definition, independent
    # of the returned SDF, including a nonzero z coordinate on both poses.
    lines = ["poses 0 2"]
    for i in (0, 1):
        parts = f"1 {i-3} 0" if decomp else "0 0 0"
        lines.extend([f"{i-2} -3 -3 0 -3 0 0 {parts} 0 0 0 0 0 0 0 0 2 0 0",
                      f"0 0 {1+i}", f"1.48 0 {1+i}", "2 0 0 0 0", "4 0 0 0 0", "none"])
    return ("\n".join(lines) + "\n").encode()


@pytest.fixture
def run_pair(pair):
    ligand, one, two = pair
    receptor = ligand.with_name("rec.dms")
    shutil.copyfile(ligand, receptor)
    cfg = dict(Inputs=dict(ligand_dms_full=str(ligand), receptor_dms_full=str(receptor)),
               Hardware=dict(ncpu=1), Outputs=dict(dir="out"),
               Settings=dict(task="screen", search_mode="fast", center_x=0., center_y=0., center_z=0.,
                             size_x=20., size_y=20., size_z=20.),
               Advanced=dict(seed=42, num_pose=3))
    for work in (one, two):
        (work / "input.yaml").write_text(yaml.safe_dump(cfg))
        (work / "request").write_bytes(
            b"DOCK3 1 42 64 20 9 5 1 0 1.0 10.0 10 3 0 0.0 0.3 no 30.0 3.0 1.0 0 0 0 0 0 \n"
            b"RD3 -10.0 -10.0 -10.0 10.0 10.0 10.0 1\nsynthetic body\n")
        (work / "response").write_bytes(response())
        (work / "out").mkdir()
        (work / "out/my.input_1.sdf").write_bytes(poses())
    return one, two, dict(config_sha256=pin(one / "input.yaml"), ligand_sha256=pin(ligand),
                          receptor_sha256=pin(receptor))


def test_separate_reader_uses_real_count_below_limit(run_pair, tmp_path):
    one, two, pins = run_pair
    trust = tmp_path / "readers"
    trust.mkdir()
    for module in (reader, preview_user):
        shutil.copyfile(module.__file__, trust / Path(module.__file__).name)
    args = [a for key, val in pins.items() for a in ("--" + key.replace("_", "-"), val)]
    result = subprocess.run([sys.executable, "-IB", trust / "preview_real_reader.py", one, two, *args],
                            cwd=tmp_path, capture_output=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["count"] == 2 and report["num_pose"] == 3 and report["seed"] == 42
    assert report["response_sha256"] == pin(one / "response")
    assert str(tmp_path).encode() not in result.stdout


def test_matching_short_prefix_needs_the_reply(run_pair):
    one, two, pins = run_pair
    for root in (one, two):
        (root / "out/my.input_1.sdf").write_bytes(poses(1))
    previous = preview_user.check(one.parent / "my.input.dms", one / "out", two / "out",
                                  ligand_sha256=pins["ligand_sha256"], num_pose=3)
    assert previous["count"] == 1
    with pytest.raises(ValueError, match="count"):
        reader.check(one, two, **pins)


@pytest.mark.parametrize("field", ["ligand_sha256", "receptor_sha256", "config_sha256"])
def test_pre_run_pins(run_pair, field):
    one, two, pins = run_pair
    pins[field] = "a" * 64
    with pytest.raises(ValueError, match="digest"):
        reader.check(one, two, **pins)


@pytest.mark.parametrize("file,old,new", [
    ("request", b"DOCK3 1 42", b"DOCK3 1 43"),
    ("request", b"64 20", b"64 0"),
    ("request", b"1.0 10.0", b"2.0 10.0"),
    ("request", b"0.0 0.3 no", b"2.0 0.3 no"),
    ("request", b"RD3 -10.", b"RD3 -11."),
    ("response", b"-2 -3", b"-1 -3"),
    ("response", b"-2 -3", b"nan -3"),
    ("response", b"1.48 0 2", b"1.49 0 2"),
    ("response", b"0 0 1\n", b"0 0 nan\n"),
    ("response", b"none\n", b"none\ntrailing\n"),
])
def test_identical_bad_copies_fail(run_pair, file, old, new):
    one, two, pins = run_pair
    for root in (one, two):
        path = root / file
        data = path.read_bytes()
        assert old in data
        path.write_bytes(data.replace(old, new))
    with pytest.raises(ValueError):
        reader.check(one, two, **pins)


@pytest.mark.parametrize("name", ["input.yaml", "request", "response"])
def test_single_copy_mismatch(run_pair, name):
    one, two, pins = run_pair
    with (two / name).open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError):
        reader.check(one, two, **pins)


def test_decomposed_static_scores_and_changed_reply_component(run_pair):
    one, two, pins = run_pair
    for root in (one, two):
        settings = yaml.safe_load((root / "input.yaml").read_bytes())
        settings["Settings"]["decomp"] = True
        (root / "input.yaml").write_text(yaml.safe_dump(settings))
        packet = (root / "request").read_bytes().replace(b"10 3 0 0.0", b"10 3 1 0.0")
        (root / "request").write_bytes(packet)
        parts = [b"-1 -1 0 0 0 0 0 0 0\n", b"-2 -2 0 0 0 0 0 0 0\n",
                 b"0 -3 -3 0 0 0 0 0 0 0\nend\n", b"ff -2 -3 1 -0.5 -1.5\nterms\n",
                 b"-1 0 0 0 0 0 0 0\n-2 0 0 0 1 0 0 0\n"]
        numerical = response(decomp=True).replace(b"none\n", b"".join(parts))
        (root / "response").write_bytes(numerical)
        (root / "out/my.input_1.sdf").write_bytes(poses(decomp=True, ff_rows=(0, 1)))
    pins["config_sha256"] = pin(one / "input.yaml")
    assert reader.check(one, two, **pins)["count"] == 2
    for root in (one, two):
        (root / "response").write_bytes(numerical.replace(b"0 0 1 -3", b"0 0 2 -3"))
    with pytest.raises(ValueError, match="pose_intra"):
        reader.check(one, two, **pins)
