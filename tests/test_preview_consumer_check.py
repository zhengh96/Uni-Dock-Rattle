"""Synthetic receipt, two neutral atoms, inert ELF. No build or docking."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess

import pytest
import yaml

from examples.tyk2 import run as demo
from scripts import preview_consumer_4dd4 as source
from scripts import preview_user
from scripts.stage import HISTORICAL_MODULES as MODULES
from tests.test_coverage_samples import fixture as make_elf
from tests.test_preview_user import poses


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else source.encode(value)
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


def seal(root, report):
    report["hashes"] = {str(p.relative_to(root)): demo.digest(p) for p in root.rglob("*")
                        if p.is_file() and p != root / "consumer.json"}
    return put(root / "consumer.json", report)


@pytest.fixture
def sample(tmp_path, monkeypatch):
    data, root, transfer = tmp_path / "data", tmp_path / "moved", tmp_path / "transfer.json"
    data.mkdir()
    with closing(sqlite3.connect(data / demo.LIGAND)) as db:
        db.executescript("""
            CREATE TABLE particle(id,anum,x,y,z,charge);
            INSERT INTO particle VALUES(0,6,0.,0.,0.,0.),(1,7,1.48,0.,0.,0.);
            CREATE TABLE ud2_atom_props(atom_id,vina_type);
            INSERT INTO ud2_atom_props VALUES(0,2),(1,4);
            CREATE TABLE bond(p0,p1,[order]);
            INSERT INTO bond VALUES(0,1,1);
        """)
    put(data / demo.RECEPTOR, b"synthetic")
    inputs = {p.name: demo.digest(p) for p in data.iterdir()}
    for module in (demo, source):
        monkeypatch.setattr(module, "INPUTS", inputs)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected execution"))
    make_elf(tmp_path)
    installed = root / "installed"
    paths = MODULES | {"pipeline.py", "bin/ud2", "versions.env", "requirements.txt"}
    files = {"engine/" + n: put(installed / "engine" / n, b"stub") for n in paths}
    dock = files["engine/libexec/dock"] = put(installed / "engine/libexec/dock",
                                             (tmp_path / "dock").read_bytes())
    manifest = files["engine/manifest.json"] = put(installed / "engine/manifest.json",
                                                   source.package_manifest(files))
    for name in source.TOOLS:
        files[name] = put(installed / name, b"never import this")
    info = dict(schema="preview-readback-v1", revision=source.REVISION, manifest=source.NATIVE,
                qualified=False, programs=8, artifacts=28, dock=dock,
                **{k: "f"*64 for k in ("actions", "compiler", "bazel", "worker", "receipt")})
    pin = put(transfer, dict(export=source.EXPORT, readback=info, files=files))
    old = Path("/previous/use")
    engine = old / "installed/engine"
    drivers = dict(demo=[old/"installed/examples/tyk2/run.py", engine, "/inputs", old/"search",
                         "--manifest-sha256", manifest],
                   cli=[engine/"bin/ud2", "input.yaml"],
                   reader=[old/"installed/scripts/preview_user.py", Path("/inputs")/demo.LIGAND,
                           old/"search/run-2/out", old/"direct/out", "--ligand-sha256",
                           inputs[demo.LIGAND], "--num-pose", "3"])
    for label, args in drivers.items():
        cwd = old / "direct" if label == "cli" else old
        cmd = ["/venv/bin/python", "-I", "-B", "-X", f"pycache_prefix={cwd}/cache", *map(str, args)]
        put(root / (label+".json"), dict(command=cmd, cwd=str(cwd), started="2026-01-01T01:00:00+00:00",
                                         exit=0, seconds=0.1))
        for ext in (".err", ".out"):
            put(root / (label+ext), b"")
    log = b"CPU task screen\nout/ligand_ejm42_enriched_1.sdf\n"
    put(root / "cli.out", log)
    raw = poses(smiles="CN", title="", decomp=True)
    for repeat in ("search/run-1", "search/run-2", "direct"):
        folder = root / repeat
        put(folder / "input.yaml", yaml.safe_dump(demo.config(Path("/inputs")), sort_keys=False).encode())
        put(folder / "ud.log", log)
        if repeat != "direct":
            put(folder / "console.log", b"example warning\n" + log)
        sdf = put(folder / source.SDF, raw)
    rows = demo.read_sdf(root / "direct" / source.SDF, *demo.check_inputs(data))
    put(root / "search/summary.json", dict(engine=dock, manifest=manifest, inputs=inputs, sdf=sdf,
                                           rdkit=demo.rdBase.rdkitVersion, poses=rows))
    put(root / "reader.out", preview_user.check(data / demo.LIGAND, root / "search/run-2/out",
                                               root / "direct/out", ligand_sha256=inputs[demo.LIGAND],
                                               num_pose=3))
    report = dict(transfer=pin, qualified=False, engine=dock, manifest=manifest, inputs=inputs,
                  sdf=sdf, poses=2, python="3.12.2 (synthetic)", packages=source.RUNTIME, install_seconds=0.1,
                  installed_bytes=sum((installed/n).stat().st_size for n in files))
    return root, data, transfer, pin, seal(root, report)


def test_moved_receipt_and_unpinned_consumption(sample):
    from scripts.preview_consumer_check import verify
    root, data, transfer, pin, digest = sample
    assert verify(*sample)["poses"] == 2
    for args in ((pin, "1"*64), ("2"*64, digest)):
        with pytest.raises(ValueError):
            verify(root, data, transfer, *args)
    (root / "direct/ud.log").write_bytes(b"new")
    with pytest.raises(ValueError):
        verify(*sample)


@pytest.mark.parametrize("fault", ["budget", "claim", "cmd", "link", "sdf", "reader", "consensus",
                                   "exit", "elf", "missing-log", "extra", "wrong-data", "version",
                                   "wrong-task", "wrong-output", "duration"])
def test_resealed_faults(sample, fault):
    from scripts.preview_consumer_check import verify
    root, data, transfer, pin, _ = sample
    result = json.loads((root / "consumer.json").read_bytes())
    if fault == "budget":
        # Repetition and all three stored SDF digests still agree after this edit.
        for p in root.rglob("input.yaml"):
            p.write_bytes(p.read_bytes().replace(b"mc_steps: 8", b"mc_steps: 9"))
            assert b"mc_steps: 9" in p.read_bytes()
        assert len({demo.digest(p) for p in root.rglob("input.yaml")}) == 1
        source.compare(json.loads((root / "search/summary.json").read_bytes()),
                       json.loads((root / "reader.out").read_bytes()),
                       json.loads(transfer.read_bytes())["files"], result["sdf"])
    elif fault == "claim":
        result["poses"] = 1
    elif fault in ("cmd", "exit"):
        path = root / "cli.json"
        command = json.loads(path.read_bytes())
        if fault == "cmd":
            command["command"][-1] = "different.yaml"
        else:
            command["exit"] = False
        put(path, command)
    elif fault == "link":
        path = root / "direct" / source.SDF
        path.unlink()
        path.hardlink_to(root / "search/run-1" / source.SDF)
    elif fault == "sdf":
        for p in root.rglob("*.sdf"):
            result["sdf"] = put(p, b"unreadable\n$$$$\n")
    elif fault in ("reader", "consensus"):
        for rel in ["reader.out"] + (["search/summary.json"] if fault == "consensus" else []):
            path = root / rel
            rows = json.loads(path.read_bytes())
            rows["poses"][0]["pose_score"] = 3.0
            put(path, rows)
    elif fault == "elf":
        put(root / "installed/engine/libexec/dock", b"other")
    elif fault == "missing-log":
        (root / "direct/ud.log").unlink()
    elif fault == "extra":
        put(root / "direct/out/old.sdf", b"stale")
    elif fault == "wrong-data":
        put(data / demo.RECEPTOR, b"changed receptor")
    elif fault == "version":
        result["packages"]["rdkit"] = "wrong"
    elif fault == "wrong-task":
        put(root / "search/run-1/ud.log", b"Scoring fixed poses on CPU\n")
    elif fault == "wrong-output":
        put(root / "cli.out", b"CPU task screen\nout/another_1.sdf\n")
    elif fault == "duration":
        result["install_seconds"] = -1.0
    with pytest.raises(ValueError):
        verify(root, data, transfer, pin, seal(root, result))
