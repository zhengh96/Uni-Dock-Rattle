"""The CLI is stubbed in these tests. The generated inputs and SDF readers are real."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest
from rdkit import Chem
import yaml


ROOT = Path(__file__).resolve().parents[1]


def test_only_two_scripts_needed_outside_the_checkout(tmp_path):
    for source in ("portable", "tyk2"):
        folder = tmp_path / source
        folder.mkdir()
        shutil.copy2(ROOT / "examples" / source / "run.py", folder)
    result = subprocess.run([sys.executable, "-I", "-B", "portable/run.py", "--help"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert "verify" in result.stdout


def test_generated_graph_and_free_search(tmp_path):
    from examples.portable import run as demo

    demo.prepare(tmp_path)
    request = yaml.safe_load(demo.CONFIG)
    assert request["Hardware"] == {"ncpu": 1}
    assert request["Settings"]["task"] == "screen"
    assert request["Settings"]["search_mode"] == "free"
    assert request["Advanced"]["randomize"] and request["Advanced"]["mc_steps"] > 0
    assert 0 < request["Advanced"]["num_pose"] <= 3
    assert request["Inputs"] == {"ligand_dms_full": "../data/propane.dms",
                                 "receptor_dms_full": "../data/pocket.dms"}
    for stem, size in [("propane", 3), ("pocket", 6)]:
        with sqlite3.connect(tmp_path / "data" / f"{stem}.dms") as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("SELECT count(*) FROM particle WHERE anum=6 AND charge=0").fetchone() == (size,)
            assert db.execute("SELECT atom_id,vina_type FROM ud2_atom_props ORDER BY atom_id").fetchall() == [
                (i, 2) for i in range(size)]
            bonds = db.execute("SELECT p0,p1,[order] FROM bond ORDER BY p0").fetchall()
            assert bonds == ([(0, 1, 1), (1, 2, 1)] if size == 3 else [])


def pose(path, fault=None):
    from examples.portable import run as demo

    with Chem.SDWriter(str(path)) as writer:
        for k in range(2):
            mol = Chem.MolFromSmiles("CCC")
            conf = Chem.Conformer(3)
            for i, (x, y, z) in enumerate(demo.LIGAND):
                conf.SetAtomPosition(i, (x + (0.01 if i == 2 and fault == "stretch" else 0),
                                         y, z + (20 if fault == "outside" else 1 + k)))
            mol.AddConformer(conf)
            mol.SetProp("ud2_molecule_name", "")
            mol.SetProp("ud2_pose_index", str(k))
            score = 0 if fault == "empty" else -2 + (-k if fault == "order" else k)
            for field in ("pose_score", "affinity_score", "binding_free_energy", "pose_inter"):
                mol.SetProp("vina_" + field, str(score))
            for field in ("pose_penalty", "pose_intra"):
                mol.SetProp("vina_" + field, "0")
            writer.write(mol)


@pytest.mark.parametrize("fault", ["stretch", "outside", "empty", "order"])
def test_pose_invariants_extend_graph_checks(tmp_path, fault):
    from examples.portable import run as demo

    sdf = tmp_path / "pose.sdf"
    pose(sdf)
    assert len(demo.poses(sdf)) == 2
    pose(sdf, fault)
    with pytest.raises(ValueError):
        demo.poses(sdf)


@pytest.fixture
def simulated(tmp_path, monkeypatch):
    from examples.portable import run as demo

    def fake_cli(args, *, cwd, **kwargs):
        assert args[1:4] == ["-I", "-B", "-X"] and args[-1] == "input.yaml"
        assert (cwd / "input.yaml").read_bytes() == demo.CONFIG
        assert kwargs["check"] is True and kwargs["timeout"] > 0
        (cwd / "out").mkdir()
        pose(cwd / demo.SDF)
        (cwd / "ud.log").write_text("CPU task screen\nout/propane_1.sdf\n")

    monkeypatch.setattr(demo, "check_release", lambda *_: "a"*64)
    monkeypatch.setattr(demo.subprocess, "run", fake_cli)
    package = tmp_path / "package"
    package.mkdir()
    return demo, package, tmp_path / "result"


@pytest.mark.parametrize("fault", ["wrong-pin", "dms", "yaml", "sdf", "log", "extra", "symlink"])
def test_movable_readback_rejects_changed_artifacts(simulated, fault):
    demo, package, dest = simulated
    pin = demo.run(package, dest, "b"*64)
    moved = dest.rename(dest.with_name("moved"))
    package.rmdir()
    report = demo.verify(moved, pin)
    assert report["engine"] == "a"*64 and len(report["poses"]) == 2
    if fault == "wrong-pin":
        pin = "0"*64
    elif fault == "symlink":
        sdf = moved / "run-1" / demo.SDF
        sdf.unlink()
        sdf.symlink_to(moved / "run-2" / demo.SDF)
    else:
        name = {"dms": "data/propane.dms", "yaml": "run-2/input.yaml",
                "sdf": "run-1/" + demo.SDF, "log": "run-1/console.log",
                "extra": "run-1/out/extra.sdf"}[fault]
        (moved / name).write_bytes(b"changed")
    with pytest.raises(ValueError):
        demo.verify(moved, pin)


def test_generated_input_remains_fixed_even_with_fresh_receipt_hash(simulated):
    demo, package, dest = simulated
    demo.run(package, dest, "b"*64)
    name = "data/pocket.dms"
    (dest / name).write_bytes(b"replacement")
    path = dest / "receipt.json"
    report = json.loads(path.read_bytes())
    report["files"][name] = hashlib.sha256(b"replacement").hexdigest()
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    with pytest.raises(ValueError, match="input"):
        demo.verify(dest, hashlib.sha256(path.read_bytes()).hexdigest())


def test_failure_keeps_logs_without_publishing_receipt(simulated, monkeypatch):
    demo, package, dest = simulated

    def fail(*args, **kwargs):
        kwargs["stdout"].write(b"failed")
        raise subprocess.CalledProcessError(9, args[0])

    monkeypatch.setattr(demo.subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        demo.run(package, dest, "b"*64)
    assert (dest / "run-1/console.log").read_bytes() == b"failed"
    assert not (dest / "receipt.json").exists() and not (dest / "run-2").exists()
    with pytest.raises(FileExistsError):
        demo.run(package, dest, "b"*64)
    with pytest.raises(ValueError):
        demo.run(package, package / "run", "b"*64)


def fixture_package(root, launcher=b"local"):
    paths = {}
    for name in ("bin/ud2", "libexec/dock", "ud2/cli.py", "ud2/__init__.py", "ud2/runner.py"):
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(launcher if name == "bin/ud2" else b"synthetic, never execute")
        path.chmod(0o700)
        paths[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    raw = json.dumps(dict(build="rattle", sha256=paths)).encode()
    (root / "manifest.json").write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def archived(simulated, monkeypatch):
    from examples.tyk2.run import check_release

    demo, package, dest = simulated
    monkeypatch.setattr(demo, "check_release", check_release)
    manifest = fixture_package(package)
    receipt = demo.run(package, dest, manifest)

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected execution during offline review")

    monkeypatch.setattr(demo.subprocess, "run", forbidden)
    return demo, package, dest, manifest, receipt


def test_independent_package_receipt_pair(archived):
    demo, package, dest, manifest, receipt = archived
    other = package.with_name("other")
    changed = fixture_package(other, launcher=b"distinct launcher")
    saved = demo.verify(dest, receipt)
    assert demo.check_release(other, changed) == saved["engine"]
    from examples.portable import check

    assert check.verify(package, dest, manifest, receipt) == saved
    with pytest.raises(ValueError, match="different package"):
        check.verify(other, dest, changed, receipt)
    with pytest.raises(ValueError, match="trusted SHA"):
        check.verify(package, dest, changed, receipt)
    with pytest.raises(ValueError, match="receipt digest"):
        check.verify(package, dest, manifest, "0"*64)
    (package / "libexec/dock").write_bytes(b"changed")
    with pytest.raises(ValueError, match="incomplete release"):
        check.verify(package, dest, manifest, receipt)


def test_independent_engine_identity(archived):
    demo, package, dest, manifest, receipt = archived
    saved = demo.verify(dest, receipt)
    saved["engine"] = "7"*64
    raw = demo.encode(saved)
    (dest / "receipt.json").write_bytes(raw)
    new_pin = hashlib.sha256(raw).hexdigest()
    assert demo.verify(dest, new_pin) == saved
    from examples.portable import check

    with pytest.raises(ValueError, match="different engine"):
        check.verify(package, dest, manifest, new_pin)


def test_aliased_sdf_keeps_original_digest(archived):
    demo, package, dest, manifest, receipt = archived
    second = dest / "run-2" / demo.SDF
    second.unlink()
    second.hardlink_to(dest / "run-1" / demo.SDF)
    assert demo.verify(dest, receipt)["manifest"] == manifest
    from examples.portable import check

    with pytest.raises(ValueError, match="same file"):
        check.verify(package, dest, manifest, receipt)
