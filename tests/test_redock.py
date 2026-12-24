import pytest
from rdkit import Chem

from bench.redock import receptor_frame_rmsd, summarize
from bench.run import collect, verify_result


def example(shift=0.0, reverse=False):
    mol = Chem.MolFromSmiles("CCC")
    coords = [(0, 0, 0), (1, 1, 0), (2, 0, 0)]
    conf = Chem.Conformer(3)
    for i, (x, y, z) in enumerate(coords[::-1] if reverse else coords):
        conf.SetAtomPosition(i, (x + shift, y, z))
    mol.AddConformer(conf)
    return mol


def test_symmetry_without_alignment():
    assert receptor_frame_rmsd(example(reverse=True), example()) == 0
    assert receptor_frame_rmsd(example(2.5, reverse=True), example()) == pytest.approx(2.5)
    with pytest.raises(ValueError, match="graphs"):
        receptor_frame_rmsd(Chem.MolFromSmiles("CNC"), example())


def test_failures_and_exact_threshold_not_counted_as_success():
    rows = [{"poses": [{"rmsd": 2.0}, {"rmsd": 0.9}]}, {"error": "no pose"}]
    summary = summarize(rows)
    assert summary["top1"]["under_2A"] == 0
    assert summary["top5"]["success"] == 0.5
    assert summary["failures"] == 1


def test_repeated_pose_and_changed_output_rejected(tmp_path):
    mol = example()
    mol.SetProp("_Name", "test")
    mol.SetProp("ud2_molecule_name", "test")
    mol.SetProp("ud2_pose_index", "0")
    mol.SetProp("vina_pose_score", "-2.1")
    mol.SetProp("vina_affinity_score", "-2.4")
    directory = tmp_path / "out"
    directory.mkdir()
    path = directory / "ligands.sdf"
    with Chem.SDWriter(str(path)) as writer:
        writer.write(mol)
    result = dict(collect(tmp_path), returncode=0)
    verify_result(tmp_path, result)
    path.write_bytes(path.read_bytes() * 2)
    with pytest.raises(ValueError, match="changed output"):
        verify_result(tmp_path, result)
    with pytest.raises(ValueError, match="repeated identity"):
        collect(tmp_path)
