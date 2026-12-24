"""Synthetic ligand batches with real SDF writes and filesystem failures."""
import errno
import os
from pathlib import Path

import pytest
from rdkit import Chem

from tests.test_stale_outputs import publish
from ud2 import runner
from ud2.dms import Atom, Molecule


@pytest.fixture
def rerun(publish, monkeypatch):
    atom = Atom(6, (0., 0., 0.), 0., 2)
    rows = [Molecule(i, i, n, str(i), atoms=[atom] * n)
            for i, n in enumerate((1, 41, 81))]
    monkeypatch.setattr(runner, "load", lambda *a, **kw: rows[:1] if kw.get("receptor") else rows)
    mol = Chem.MolFromSmiles("C")
    monkeypatch.setattr(runner, "records", lambda *a: [mol])
    mol.SetProp("Frame", "31")
    old = publish()
    assert len(old) == 3
    mol.SetProp("Frame", "26")
    return old, publish


def snapshot(root):
    return {p.name: (p.lstat().st_ino, p.read_bytes() if p.is_file() else None)
            for p in root.iterdir()}


def test_directory_at_last_destination_preserves_earlier_files(tmp_path, rerun):
    (_, _, last), run = rerun
    last.unlink()
    last.mkdir()
    before = snapshot(tmp_path)
    with pytest.raises(IsADirectoryError):
        run()
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("absent", [None, 0, 1, 2])
def test_replace_failure_restores_original_entries(tmp_path, rerun, monkeypatch, absent):
    paths, run = rerun
    if absent is not None:
        paths[absent].unlink()
    before = snapshot(tmp_path)
    replace = Path.replace

    def interrupt(src, dst):
        if dst == paths[2]:
            raise OSError(errno.EIO, "publish interrupted")
        return replace(src, dst)

    monkeypatch.setattr(Path, "replace", interrupt)
    with pytest.raises(OSError, match="publish interrupted"):
        run()
    assert snapshot(tmp_path) == before


def test_an_existing_link_is_replaced_without_touching_its_target(tmp_path, rerun):
    paths, run = rerun
    original = tmp_path / "original"
    paths[0].rename(original)
    paths[0].symlink_to(original)
    src = original.read_bytes()
    assert run() == paths
    assert original.read_bytes() == src
    for path in paths:
        assert not path.is_symlink()
        assert next(iter(Chem.SDMolSupplier(str(path)))).GetProp("Frame") == "26"
    assert set(tmp_path.iterdir()) == {*paths, original}


def test_failed_restore_retains_original_and_continues_rollback(tmp_path, rerun, monkeypatch):
    paths, run = rerun
    original = snapshot(tmp_path)
    replace = Path.replace

    def interrupt(src, dst):
        if dst == paths[2]:
            raise OSError(errno.EIO, "publish interrupted")
        if dst == paths[1] and src.parent.name.startswith(".ud2-restore-"):
            raise OSError(errno.EIO, "restore interrupted")
        return replace(src, dst)

    monkeypatch.setattr(Path, "replace", interrupt)
    with pytest.raises(RuntimeError, match="incomplete SDF rollback") as error:
        run()
    assert "publish interrupted" in str(error.value.__cause__)
    backup, = tmp_path.glob(".ud2-restore-*")
    assert str(backup) in str(error.value) and "restore interrupted" in str(error.value)
    assert snapshot(backup)[paths[1].name] == original[paths[1].name]
    for path in paths[0], paths[2]:
        assert snapshot(tmp_path)[path.name] == original[path.name]


def test_snapshot_error_does_not_replace_outputs(tmp_path, rerun, monkeypatch):
    paths, run = rerun
    original = snapshot(tmp_path)
    link = runner.os.link

    def interrupt(src, dst, **kwargs):
        if src == paths[1]:
            raise OSError(errno.EIO, "snapshot interrupted")
        link(src, dst, **kwargs)

    monkeypatch.setattr(runner.os, "link", interrupt)
    with pytest.raises(OSError, match="snapshot interrupted"):
        run()
    assert snapshot(tmp_path) == original


@pytest.mark.parametrize("kind", ["regular", "new", "linked", "relative"])
def test_error_reported_after_rename(tmp_path, rerun, monkeypatch, kind):
    (first, _, last), run = rerun
    if kind != "regular":
        last.unlink()
    if kind == "linked":
        last.hardlink_to(first)
    elif kind == "relative":
        last.symlink_to(first.name)
    before = snapshot(tmp_path)
    replace = Path.replace

    def late(src, dst):
        result = replace(src, dst)
        if dst == last and not src.parent.name.startswith(".ud2-restore-"):
            raise OSError(errno.EIO, "late I/O error")
        return result

    monkeypatch.setattr(Path, "replace", late)
    with pytest.raises(OSError, match="late I/O error"):
        run()
    assert snapshot(tmp_path) == before
    if kind == "relative":
        assert last.readlink() == Path(first.name)


def test_single_output_does_not_replace_a_fifo(tmp_path, publish):
    path = tmp_path / "test[1].v2_1.sdf"
    os.mkfifo(path)
    with pytest.raises(ValueError, match="unsupported batch output"):
        publish()
    assert path.is_fifo()
    assert list(tmp_path.iterdir()) == [path]
