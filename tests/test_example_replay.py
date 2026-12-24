"""Synthetic packaging and reader tests. The inert ELF is never executed."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest
from rdkit import Chem

from scripts import example_replay as replay
from scripts import preview_user, stage
from tests.test_coverage_samples import fixture as inert_elf
from tests.test_example_input import case, molecule


def artificial_pose(title="synthetic", score="0.000"):
    mol = molecule("CCO")
    for key in ("_Name", "ud2_molecule_name"):
        mol.SetProp(key, title)
    mol.SetProp("ud2_pose_index", "0")
    mol.SetProp("ud2_n_heavy", "3.000")
    for field in preview_user.LABELS:
        mol.SetProp("ud2_" + field, "0.000")
    for field in preview_user.SCORES:
        mol.SetProp("vina_" + field, score if field == "pose_score" else "0.000")
    mol.SetProp("ud2_heavy_type", "2.0000 3.0000 11.0000")
    for field in ("class", "apolar", "polar", "hbond"):
        mol.SetProp("ud2_heavy_" + field, "0.0000 0.0000 0.0000")
    out = io.StringIO()
    with Chem.SDWriter(out) as writer:
        writer.write(mol)
    return out.getvalue().encode()


def setup(case, before="", data=None, build="rattle", elf=None):
    ligand, receptor, root, center = case
    pkg = root.parent/"engine"
    inert_elf(root.parent)
    script = f"""
import os, sys
from pathlib import Path
assert sys.flags.isolated and sys.flags.dont_write_bytecode
assert sys.argv[1:] == ["input.yaml"] and "PYTHONPATH" not in os.environ
assert Path.cwd().name in ("one", "two") and not Path("out").exists()
assert Path("input.yaml").is_file() and Path("data/ligand.dms").is_file()
assert Path("data/receptor.dms").is_file() and not Path("request.txt").exists()
data = {artificial_pose() if data is None else data!r}
{before}
Path("out").mkdir()
Path("out/ligand_1.sdf").write_bytes(data)
msg = "CPU task screen\\nout/ligand_1.sdf\\n"
Path("ud.log").write_text(msg)
print(msg, end="")
"""
    files = dict.fromkeys(stage.MODULES | set(stage.RIGHTS) | {"requirements.txt", "versions.env", "pipeline.py"},
                          b"# stub\n")
    files["libexec/dock"] = (root.parent/"dock").read_bytes() if elf is None else elf
    files["bin/ud2"] = script.encode()
    for name, raw in files.items():
        path = pkg/name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
        path.chmod(0o700 if name in {"bin/ud2", "libexec/dock"} else 0o600)
    pins = {k: sha256(v).hexdigest() for k, v in files.items()}
    raw = json.dumps(dict(build=build, qualified=False, scope="synthetic-test", sha256=pins)).encode()
    (pkg/"manifest.json").write_bytes(raw)
    return dict(package=pkg, ligand=ligand, receptor=receptor, dest=root, center=center,
                launcher_sha256=pins["bin/ud2"], dock_sha256=pins["libexec/dock"],
                manifest_sha256=sha256(raw).hexdigest())


def test_replay_and_offline_only(case, monkeypatch):
    args = setup(case)
    monkeypatch.setenv("PYTHONPATH", "/untrusted/path")
    pin = replay.replay(**args)
    dest = args["dest"]
    raw = (dest/"receipt.json").read_bytes()
    assert sha256(raw).hexdigest() == pin
    result = json.loads(raw)
    assert result["qualified"] is False and result["output"]["count"] == 1
    assert result["output"]["poses"][0]["pose_score"] == 0
    assert result["wall_ns"] > 0 and result["archive_bytes"] > 0
    assert result["case"] == stage.sha(dest/"case/manifest.json")
    assert [c["returncode"] for c in result["calls"]] == [0, 0]
    assert all(c["wall_ns"] > 0 and c["cpu_s"] >= 0 for c in result["calls"])
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("unexpected execution"))
    with pytest.raises(FileExistsError):
        replay.replay(**args)
    assert replay.replay(**args, receipt_sha256=pin) == pin
    with pytest.raises(ValueError):
        replay.replay(**args, receipt_sha256="0"*64)
    (dest/"two/ud.log").write_text("changed")
    with pytest.raises(ValueError):
        replay.replay(**args, receipt_sha256=pin)
    assert not (dest/"failure.json").exists()


@pytest.mark.parametrize("target", ["manifest_sha256", "launcher_sha256", "dock_sha256",
                                    "cache", "tamper", "link", "development", "not-elf"])
def test_refuse_before_launch(case, target):
    args = setup(case, build="rustc-development" if target == "development" else "rattle",
                 elf=b"not executable" if target == "not-elf" else None)
    pkg = args["package"]
    if target.endswith("sha256"):
        args[target] = "0"*64
    if target == "cache":
        (pkg/"ud2/cli.pyc").write_bytes(b"extra")
    if target == "tamper":
        (pkg/"ud2/config.py").write_bytes(b"changed")
    if target == "link":
        (pkg.parent/"alias").hardlink_to(pkg/"bin/ud2")
    with pytest.raises(ValueError):
        replay.replay(**args)
    fail = json.loads((args["dest"]/"failure.json").read_text())
    assert fail["calls"] == [] and fail["stage"] == "package"
    assert not (args["dest"]/"one").exists()


@pytest.mark.parametrize("data,before", [
    (b"", ""),
    (artificial_pose(title="different"), ""),
    (artificial_pose(score=""), ""),
    (artificial_pose(score="nan"), ""),
    (None, 'if Path.cwd().name == "two": data = data.replace(b"0.000\\n", b"1.000\\n", 1)'),
    (None, 'Path("data/ligand.dms").write_bytes(b"wrong")'),
    (None, 'Path("old.sdf").write_bytes(data)'),
])
def test_no_success_for_wrong_outputs(case, data, before):
    args = setup(case, before, data)
    with pytest.raises(ValueError):
        replay.replay(**args)
    assert (args["dest"]/"one/out/ligand_1.sdf").is_file()
    assert (args["dest"]/"failure.json").exists()
    assert not (args["dest"]/"receipt.json").exists()


@pytest.mark.parametrize("timeout", [False, True])
def test_stop_after_first_failure(case, timeout, monkeypatch):
    if timeout:
        monkeypatch.setattr(replay, "TIMEOUT", 0.5)
    args = setup(case, 'print("test", file=sys.stderr, flush=True)\n'
                 + ('import time; time.sleep(20)' if timeout else 'sys.exit(14)'))
    with pytest.raises((ValueError, subprocess.TimeoutExpired)):
        replay.replay(**args)
    root = args["dest"]
    record = json.loads((root/"failure.json").read_text())
    call, = record["calls"]
    assert record["stage"] == "one" and call["timeout"] is timeout
    assert call["returncode"] == (-9 if timeout else 14)
    assert (root/"one/stderr").read_bytes() == b"test\n"
    assert not (root/"two").exists()


def test_offline_original_input_binding(case):
    args = setup(case)
    pin = replay.replay(**args)
    args["ligand"].write_bytes(args["ligand"].read_bytes().replace(b"synthetic", b"swapped"))
    with pytest.raises(ValueError):
        replay.replay(**args, receipt_sha256=pin)


def test_independent_raw_graph_check(case):
    ligand, _, root, _ = case
    replay.example_input.prepare(*case)
    dms = root/"data/ligand.dms"
    db = sqlite3.connect(dms)
    db.execute("UPDATE particle SET anum=7 WHERE id=0")
    db.commit()
    db.close()
    with pytest.raises(ValueError, match="identities"):
        replay.source_identity(ligand, dms)


def test_second_launch_must_not_rewrite_first(case):
    args = setup(case, """
if Path.cwd().name == "two":
    data = data.replace(b"0.000\\n", b"1.000\\n", 1)
    assert b"1.000\\n" in data
    Path("../one/out/ligand_1.sdf").write_bytes(data)
""")
    with pytest.raises(ValueError):
        replay.replay(**args)
    assert (args["dest"]/"failure.json").exists()


@pytest.mark.parametrize("field,value", [
    ("returncode", 1), ("timeout", True), ("folder", "two"), ("wall_ns", -1), ("cpu_s", -1),
])
def test_bad_launch_record_with_matching_digest(case, field, value):
    args = setup(case)
    replay.replay(**args)
    path = args["dest"]/"receipt.json"
    receipt = json.loads(path.read_bytes())
    receipt["calls"][0][field] = value
    path.write_bytes(replay.encode(receipt))
    with pytest.raises(ValueError):
        replay.replay(**args, receipt_sha256=stage.sha(path))


@pytest.mark.parametrize("center", [
    ["0", "0", "1"], ["0", "0", "1e-400"], ["0", "0", "nan"], ["0", "0", "00_0"],
    ["0", "0", False], ["0", "0", 0], ["0", "0", ["0"]], ["0", "0"], "000", None,
])
def test_wrong_receipt_center_with_matching_digest(case, center):
    args = setup(case)
    replay.replay(**args)
    path = args["dest"]/"receipt.json"
    report = json.loads(path.read_bytes())
    report["center"] = center
    path.write_bytes(replay.encode(report))
    with pytest.raises(ValueError, match="center"):
        replay.replay(**args, receipt_sha256=stage.sha(path))


def test_equivalent_receipt_center_spellings(case):
    args = {**setup(case), "center": [1, -2.5, 0]}
    pin = replay.replay(**args)
    path = args["dest"]/"receipt.json"
    args["center"] = [1.0, -2.5, 0.0]
    assert replay.replay(**args, receipt_sha256=pin) == pin
    report = json.loads(path.read_bytes())
    report["center"] = ["+1.00", "-25e-1", "-0"]
    path.write_bytes(replay.encode(report))
    new_pin = stage.sha(path)
    assert replay.replay(**args, receipt_sha256=new_pin) == new_pin
    args["center"][0] = 2
    with pytest.raises(ValueError):
        replay.replay(**args, receipt_sha256=new_pin)


def test_command_outside_checkout(case):
    args = setup(case)
    cmd = [sys.executable, "-IB", replay.__file__]
    params = [args[k] for k in ("package", "ligand", "receptor", "dest")] + ["--center", "0", "0", "0"]
    for name in ("manifest", "launcher", "dock"):
        params.extend(["--" + name + "-sha256", args[name+"_sha256"]])
    cwd = args["dest"].parent
    run = subprocess.check_output([*cmd, "run", *params], cwd=cwd).strip().decode()
    assert run == stage.sha(args["dest"]/"receipt.json")
    checked = subprocess.check_output([*cmd, "verify", *params, "--receipt-sha256", run], cwd=cwd)
    assert checked == (run+"\n").encode()
