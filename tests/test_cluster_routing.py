from rdkit import Chem

from bench.cluster_routing import read_records


def record(tmp_path, label, earlier, score="2.5", x=1.0):
    work = tmp_path / label
    (work / "out").mkdir(parents=True)
    mol = Chem.MolFromSmiles("CO")
    pos = Chem.Conformer(2)
    pos.SetAtomPosition(0, (x, 0., 0.))
    pos.SetAtomPosition(1, (2., 0., 0.))
    mol.AddConformer(pos)
    mol.SetProp("vina_pose_score", score)
    mol.SetProp("vina_affinity_score", "-0.5")
    mol.SetProp("ud2_pose_index", "0")
    names = ["other", "query"] if earlier else ["query"]
    with Chem.SDWriter(str(work / "out/items.sdf")) as writer:
        for name in names:
            mol.SetProp("_Name", name)
            mol.SetProp("ud2_molecule_name", name)
            writer.write(mol)
    return read_records(work, set(names))[1]["query"]


def test_sdf_writer_record_counters_are_not_ligand_changes(tmp_path):
    assert record(tmp_path, "a", True) == record(tmp_path, "b", False)


def test_score_and_coordinate_changes_remain_visible(tmp_path):
    before = record(tmp_path, "a", True)
    assert before != record(tmp_path, "b", True, score="2.51")
    assert before != record(tmp_path, "c", True, x=1.1)
