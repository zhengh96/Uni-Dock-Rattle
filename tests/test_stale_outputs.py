"""Exercise the real draft and publication path with synthetic docking output."""
from pathlib import Path
from subprocess import CompletedProcess

import pytest
from rdkit import Chem

from ud2 import runner
from ud2.config import resolve
from ud2.dms import Atom, Molecule


@pytest.fixture
def publish(tmp_path, monkeypatch):
    # A punctuation-bearing stem must be matched literally.
    ligand = tmp_path / "test[1].v2.dms"
    atom = Atom(6, (0., 0., 0.), 0., 2)
    mol = Molecule(0, 0, 1, "carbon", atoms=[atom])
    monkeypatch.setattr(runner, "load", lambda *a, **kw: [mol])
    monkeypatch.setattr(runner.forcefield, "prepare", lambda *a: None)
    monkeypatch.setattr(runner, "selected_poses", lambda *a: [])
    monkeypatch.setattr(runner.subprocess, "run", lambda *a, **kw: CompletedProcess([], 0, ""))
    monkeypatch.setattr(runner, "records", lambda stream, cfg, *a: [] if cfg.selected else [Chem.MolFromSmiles("C")])

    def run(selected=False):
        cfg = resolve(dict(Inputs=dict(ligand_dms_full=ligand, receptor_dms_full="rec",
                                       selected_poses="empty.db" if selected else None),
                           Outputs=dict(dir=tmp_path), Hardware=dict(ncpu=1),
                           Settings=dict(task="score", center_x=0, center_y=0, center_z=0,
                                         size_x=10, size_y=10, size_z=10)))
        return runner.execute(cfg, binary=Path(__file__))

    return run


@pytest.mark.parametrize("group,selected", [(2, False), (12, True)])
def test_reduced_batch_count_never_mixes_or_overwrites_prior_results(tmp_path, publish, group, selected):
    old = {"test[1].v2_1.sdf": b"previous first", f"test[1].v2_{group}.sdf": b"previous later"}
    for name, blob in old.items():
        (tmp_path / name).write_bytes(blob)
    with pytest.raises(ValueError, match="stale"):
        publish(selected)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == old


def test_rerun_preserves_other_stems_and_can_emit_a_zero_pose_file(tmp_path, publish):
    extras = ("test1.v2_2.sdf", "test[1].v2_other_2.sdf", "test[1].v2_2.sdf.bak")
    for name in extras:
        (tmp_path / name).write_bytes(b"other")
    output, = publish()
    assert output.name == "test[1].v2_1.sdf" and output.stat().st_size
    assert publish(selected=True) == [output]
    assert not output.stat().st_size
    assert all((tmp_path / name).read_bytes() == b"other" for name in extras)


@pytest.fixture
def frame(publish, monkeypatch):
    marker = Chem.MolFromSmiles("C")
    marker.SetProp("Frame", "31")
    monkeypatch.setattr(runner, "records", lambda *args: [marker])
    return marker


def test_rerun_replaces_equal_size_records(publish, frame):
    path, = publish()
    before = path.read_bytes()
    first, = Chem.SDMolSupplier(str(path))
    assert first.GetProp("Frame") == "31"

    frame.SetProp("Frame", "26")
    again, = publish()
    assert again == path
    after = again.read_bytes()
    assert len(before) == len(after) > 0
    second, = Chem.SDMolSupplier(str(again))
    assert second.GetProp("Frame") == "26"
    assert after != before


def test_failed_rerun_keeps_previous_record(tmp_path, publish, frame, monkeypatch):
    path, = publish()
    before = path.read_bytes()
    assert before

    def interrupted(*args):
        frame.SetProp("Frame", "26")
        yield frame
        raise ValueError("incomplete response")

    monkeypatch.setattr(runner, "records", interrupted)
    with pytest.raises(ValueError, match="incomplete response"):
        publish()
    assert list(tmp_path.iterdir()) == [path]
    assert path.read_bytes() == before
