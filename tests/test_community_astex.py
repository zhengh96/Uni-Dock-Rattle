"""Offline controls with a synthetic two-atom database. No search or external data."""
from contextlib import nullcontext
from hashlib import sha256
import json
import shutil

import pytest
import yaml

from bench import prepare
from scripts import community_astex as demo
from tests.test_preview_user import pair, poses


def pin(data):
    return sha256(data).hexdigest()


@pytest.fixture
def source(pair, tmp_path, monkeypatch):
    ligand, _, _ = pair
    folder = tmp_path/"authorized"
    folder.mkdir()
    (folder/"ligand.dms").write_bytes(ligand.read_bytes())
    (folder/"receptor.dms").write_bytes(b"synthetic receptor")
    grid = dict(center_x=0., center_y=1., center_z=-1., size_x=25, size_y=25, size_z=25)
    (folder/"grid.json").write_text(json.dumps(grid, sort_keys=True))
    monkeypatch.setattr(demo, "INPUTS", {p.name: pin(p.read_bytes()) for p in folder.iterdir()})
    monkeypatch.setattr(demo, "EXPECTED_SDF", pin(poses(10)))
    return folder


def finish(root, sdf):
    (root/"out").mkdir()
    (root/"out/ligand_1.sdf").write_bytes(sdf)
    (root/"ud.log").write_bytes(b"CPU task screen\nout/ligand_1.sdf\n")


def test_portable_and_independently_readable(source, tmp_path):
    root = tmp_path/"case"
    report = demo.prepare_case(source, root)
    assert report["inputs"] == demo.INPUTS
    assert report["config"] == pin((root/"input.yaml").read_bytes())
    cfg = yaml.safe_load((root/"input.yaml").read_bytes())
    assert cfg["Inputs"] == {"ligand_dms_full": "data/ligand.dms", "receptor_dms_full": "data/receptor.dms"}
    assert cfg["Settings"]["center_z"] == -1. and cfg["Settings"]["search_mode"] == "fast"
    assert cfg["Hardware"]["ncpu"] == 1 and cfg["Advanced"]["seed"] == 1234567
    moved = root.rename(tmp_path/"moved")
    assert demo.ready(moved) == report
    finish(moved, poses(10))
    result = demo.check(moved)
    assert result["count"] == 10 and result["sdf"] == demo.EXPECTED_SDF
    assert not result["qualified"] and str(tmp_path) not in json.dumps(result)
    with pytest.raises(ValueError):
        demo.ready(moved)


@pytest.mark.parametrize("fault", ["ligand.dms", "receptor.dms", "grid.json", "extra", "link", "missing"])
def test_incomplete_or_different_inputs(source, tmp_path, fault):
    dest = tmp_path/"new"
    if fault == "link":
        link = source/"grid.json"
        link.symlink_to(link.rename(tmp_path/"same-grid"))
    elif fault == "missing":
        (source/"ligand.dms").unlink()
    else:
        (source/fault).write_bytes(b"changed")
    with pytest.raises(ValueError):
        demo.prepare_case(source, dest)
    assert not dest.exists()


def test_refuse_symlink_parent_before_writing(source, tmp_path):
    actual = tmp_path/"actual"
    actual.mkdir()
    alias = tmp_path/"alias"
    alias.symlink_to(actual, target_is_directory=True)
    with pytest.raises(ValueError):
        demo.prepare_case(source, alias/"created")
    assert not (actual/"created").exists()


def test_refuse_reuse_or_nested_output(source, tmp_path):
    with pytest.raises(ValueError):
        demo.prepare_case(source, source/"work")
    dest = tmp_path/"case"
    demo.prepare_case(source, dest)
    with pytest.raises(FileExistsError):
        demo.prepare_case(source, dest)
    demo.ready(dest)


@pytest.mark.parametrize("fault", ["config", "data", "log", "foreign", "stale", "truncated", "score", "redirect"])
def test_refuse_wrong_result_even_with_aligned_digest(source, tmp_path, monkeypatch, fault):
    root = tmp_path/"case"
    demo.prepare_case(source, root)
    sdf = poses(10)
    if fault == "foreign":
        sdf = poses(10, title="other")
    if fault == "truncated":
        sdf = poses(9)
    if fault == "score":
        sdf = poses(10, fault=("vina_pose_score", "nan"))
    if fault == "redirect":
        sdf += b"\n"
    if fault != "redirect":
        monkeypatch.setattr(demo, "EXPECTED_SDF", pin(sdf))
    finish(root, sdf)
    if fault == "config":
        path = root/"input.yaml"
        path.write_text(path.read_text().replace("1234567", "1234568"))
    elif fault == "data":
        (root/"data/receptor.dms").write_bytes(b"changed")
    elif fault == "log":
        (root/"ud.log").write_bytes(b"")
    elif fault == "stale":
        (root/"out/old.sdf").touch()
    with pytest.raises(ValueError):
        demo.check(root)


@pytest.mark.parametrize("changed", [False, True])
def test_archive_adapter_only_requests_prepared_1g9v(source, tmp_path, monkeypatch, changed):
    archive = tmp_path/"source.zip"
    upstream = tmp_path/"trusted"
    monkeypatch.setattr(prepare, "archive", lambda path: nullcontext(path))
    monkeypatch.setattr(prepare, "load_annotations", lambda path: path)
    monkeypatch.setattr(prepare, "centers", lambda z, group: {"1G9V": [1., 2., 3.]})

    def convert(z, group, name, center, module, dest):
        assert (z, group, name, center, module) == (archive, "Astex", "1G9V", [1., 2., 3.], upstream)
        shutil.copytree(source, dest)
        if changed:
            (dest/"ligand.dms").write_bytes(b"same name, different bytes")

    monkeypatch.setattr(prepare, "prepare_dock", convert)
    dest = tmp_path/"case"
    if changed:
        with pytest.raises(ValueError):
            demo.from_archive(archive, upstream, dest)
        assert not dest.exists()
    else:
        assert demo.from_archive(archive, upstream, dest) == demo.ready(dest)
