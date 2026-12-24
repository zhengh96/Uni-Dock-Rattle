"""Offline fixtures. No upstream executable, prepared data or search is needed."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import zipfile

import pytest
import yaml

from bench import community_input as tool


SNAPSHOT = Path("unidock/unidock_engine/test/data/ff_minimize/tyk2")
UPSTREAM = "bd2c5a876ac95e2047f53b2faf5c34325614fa6e"
PIN = "5" * 64


def test_documented_setup_preserves_installed_package(tmp_path):
    """Exercise the setup block alone, with a manifest fixture and no build tree."""
    project = Path(__file__).resolve().parents[1]
    guide = (project / "docs/community-tyk2.md").read_text()
    setup = guide.split("```bash\n", 1)[1].split("```", 1)[0]
    package = tmp_path / "installed package"
    package.mkdir()
    raw = b"manifest fixture"
    (package / "manifest.json").write_bytes(raw)
    pin = sha256(raw).hexdigest()
    env = dict(os.environ, TMPDIR=str(tmp_path), project=str(project),
               package=str(package), manifest_sha=pin)
    after = '''
    test "$package" = "$1"
    test "$manifest_sha" = "$2"
    test "$UNIDOCK_REV" = "$3"
    test "$example" = "$project/examples/tyk2/run.py"
    test "$PWD" = "$work"
    test "$PWD" != "$project"
    '''
    subprocess.run(["bash", "-c", setup + after, "example", str(package), pin, UPSTREAM],
                   cwd=tmp_path, env=env, check=True)
    env["manifest_sha"] = "0" * 64
    assert subprocess.run(["bash", "-c", setup], cwd=tmp_path, env=env).returncode != 0


@pytest.fixture
def files(tmp_path, monkeypatch):
    # Keep the normal digest and file checks, replacing just the fixture bytes.
    data = {name: name.encode() for name in tool.demo.INPUTS}
    monkeypatch.setattr(tool.demo, "INPUTS", {n: sha256(b).hexdigest() for n, b in data.items()})
    folder = tmp_path / "upstream" / SNAPSHOT
    folder.mkdir(parents=True)
    for name, blob in data.items():
        (folder / name).write_bytes(blob)
    return folder


def archive(source, dest, names):
    if dest.suffix == ".zip":
        with zipfile.ZipFile(dest, "w") as z:
            for name in names:
                z.writestr(name, (source / Path(name).name).read_bytes())
    else:
        with tarfile.open(dest, "w:gz") as tar:
            for name in names:
                blob = (source / Path(name).name).read_bytes()
                member = tarfile.TarInfo(name)
                member.size = len(blob)
                tar.addfile(member, io.BytesIO(blob))
    return dest


@pytest.mark.parametrize("kind", ["folder", "snapshot", "tar.gz", "zip"])
def test_only_pinned_files_become_portable_inputs(files, tmp_path, kind):
    dest = tmp_path / "fresh folder"
    extra = files / "other.dms"
    extra.write_bytes(b"ignored")
    source = files if kind == "folder" else tmp_path / "upstream"
    if kind in {"tar.gz", "zip"}:
        top = f"unidock-agent-{UPSTREAM}/" if kind == "zip" else ""
        entries = [top + str(SNAPSHOT / p.name) for p in files.iterdir()]
        entries.append("../other.dms")
        source = archive(files, tmp_path / f"archive.{kind}", entries)
    tool.prepare(source, dest)
    assert not (tmp_path / "other.dms").exists()
    assert {p.name for p in (dest / "data").iterdir()} == set(tool.demo.INPUTS)
    for name in tool.demo.INPUTS:
        path = dest / "data" / name
        assert path.read_bytes() == name.encode() and not path.samefile(files / name)
    assert yaml.safe_load((dest / "input.yaml").read_text()) == tool.demo.config(Path("data"))
    with pytest.raises(FileExistsError):
        tool.prepare(source, dest)


@pytest.mark.parametrize("problem", ["digest", "symlink", "missing", "wrong-prefix", "ambiguous"])
def test_bad_input_stops_before_launch(files, tmp_path, monkeypatch, problem):
    name = tool.demo.LIGAND
    source = files
    if problem in {"wrong-prefix", "ambiguous"}:
        entries = [str(SNAPSHOT / n) for n in tool.demo.INPUTS]
        if problem == "wrong-prefix":
            entries = ["unidock-agent-main/" + n for n in entries]
        else:
            entries.append(f"unidock-agent-{UPSTREAM}/" + entries[0])
        source = archive(files, tmp_path / "bad.zip", entries)
    elif problem == "digest":
        (files / name).write_bytes(b"not the fixture")
    else:
        (files / name).rename(files / "real")
        if problem == "symlink":
            (files / name).symlink_to("real")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected launch"))
    with pytest.raises((OSError, ValueError)):
        tool.run(tmp_path / "package", source, tmp_path / "result", PIN)
    assert not (tmp_path / "result/receipt.json").exists()


def fake_driver(command, *, check):
    assert check and command[1:3] == ["-I", "-B"]
    assert Path(command[3]).parts[-3:] == ("examples", "tyk2", "run.py")
    assert command[-2:] == ["--manifest-sha256", PIN]
    data, dest = map(Path, command[5:7])
    blob = b"synthetic result"
    dest.mkdir()
    for index in (1, 2):
        folder = dest / f"run-{index}"
        (folder / "out").mkdir(parents=True)
        (folder / "input.yaml").write_text(yaml.safe_dump(tool.demo.config(data), sort_keys=False))
        (folder / "out/ligand_ejm42_enriched_1.sdf").write_bytes(blob)
        (folder / "console.log").write_text("synthetic console")
        (folder / "ud.log").write_text("synthetic log")
    summary = dict(engine="1" * 64, manifest=PIN, inputs=tool.demo.INPUTS, sdf=sha256(blob).hexdigest(),
                   poses=[{"index": 0}], rdkit=tool.demo.rdBase.rdkitVersion)
    (dest / "summary.json").write_text(json.dumps(summary))


@pytest.fixture
def completed(files, tmp_path, monkeypatch):
    # The real SQLite and RDKit readers have direct tests in test_community_tyk2.py.
    monkeypatch.setattr(subprocess, "run", fake_driver)
    monkeypatch.setattr(tool.demo, "check_release", lambda *a: "1" * 64)
    monkeypatch.setattr(tool.demo, "check_inputs", lambda *a: ([], []))
    monkeypatch.setattr(tool.demo, "read_sdf", lambda *a: [{"index": 0}])
    dest = tmp_path / "example"
    pin = tool.run(tmp_path / "package", files, dest, PIN)
    assert pin == tool.demo.digest(dest / "receipt.json")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("verifier ran a search"))
    return dest.rename(tmp_path / "moved"), pin


def test_offline_recheck_needs_no_package_and_does_not_launch(completed):
    root, pin = completed
    assert tool.verify(root, pin)["poses"] == [{"index": 0}]
    with pytest.raises(ValueError):
        tool.verify(root, "0" * 64)


@pytest.mark.parametrize("path", [
    "input.yaml", "data/receptor_enriched.dms", "search/run-1/input.yaml", "search/run-2/console.log",
    "search/run-1/out/ligand_ejm42_enriched_1.sdf", "search/run-2/out/stale.sdf", "search/summary.json",
])
def test_mutation_or_leftover_never_passes(completed, path):
    root, pin = completed
    (root / path).write_bytes(b"replaced")
    with pytest.raises(ValueError):
        tool.verify(root, pin)


def test_independent_reparse_rejects_disagreement_even_with_matching_hash(completed, monkeypatch):
    root, pin = completed
    monkeypatch.setattr(tool.demo, "read_sdf", lambda *a: [{"index": 1}])
    with pytest.raises(ValueError):
        tool.verify(root, pin)


def test_failed_driver_never_leaves_a_valid_receipt(files, tmp_path, monkeypatch):
    def error(*args, **kwargs):
        raise subprocess.CalledProcessError(2, "example")

    monkeypatch.setattr(subprocess, "run", error)
    root = tmp_path / "trial"
    with pytest.raises(subprocess.CalledProcessError):
        tool.run(tmp_path / "package", files, root, PIN)
    assert (root / "input.yaml").is_file()
    assert not (root / "receipt.json").exists()
