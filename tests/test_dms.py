import shutil
import sqlite3

import pytest

from ud2.dms import InconsistentTypes, Molecule, load, selected_poses


def test_explicit_hydrogen_labels_are_not_a_count_check(tyk2):
    path = tyk2 / "receptor_enriched.dms"
    with pytest.raises(ValueError, match="2314/4667 hydrogen labels"):
        load(path, receptor=True)
    with pytest.warns(InconsistentTypes, match="Preserving explicit"):
        (mol,) = load(path, receptor=True, strict=False)
    assert sum(a.element == 1 for a in mol.atoms) == sum(a.kind == 0 for a in mol.atoms) == 2319
    assert sum(a.element != 1 and a.kind == 0 for a in mol.atoms) == 1157
    assert sum(a.element == 1 and a.kind != 0 for a in mol.atoms) == 1157
    assert (mol.atoms[60].name, mol.atoms[60].element, mol.atoms[60].kind) == ("ND1", 7, 0)


def test_single_molecule_and_invalid_indices(tmp_path, tyk2):
    path = tmp_path / "ligand.dms"
    shutil.copyfile(tyk2 / "ligand_ejm42_enriched.dms", path)
    (lig,) = load(path)
    assert (lig.size, len(lig.torsions), len(lig.bonds), len(lig.exclusions)) == (35, 4, 36, 167)
    assert len(lig.torsions[0].ranges) > 1
    (no_ranges,) = load(path, use_ranges=False)
    assert len(no_ranges.torsions[0].ranges) == 1
    with sqlite3.connect(path) as db:
        db.execute("UPDATE ud2_torsions SET mobile_atoms='0,1,35' WHERE torsion_id=0")
    with pytest.raises(ValueError, match="atom 35 outside molecule"):
        load(path, strict=False)


def test_input_does_not_create_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load(tmp_path / "missing.dms")
    assert not (tmp_path / "missing.dms").exists()


def test_bias_rows_ungrouped_atoms_and_ring_order(tmp_path, tyk2):
    path = tmp_path / "ligand.dms"
    shutil.copyfile(tyk2 / "ligand_ejm42_enriched.dms", path)
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE ud2_bias(atom_id, ref_x, ref_y, ref_z, v_set, r);
            INSERT INTO ud2_bias VALUES (0,1,2,3,4,5),(1,6,7,8,9,10),(0,1,1,1,1,1);
            CREATE TABLE ud2_ring_bias(ring_row,cx,cy,cz,nx,ny,nz,v_set);
            INSERT INTO ud2_ring_bias VALUES (2,1,1,1,0,0,2,1);
            CREATE TABLE ud2_ring_bias_atoms(ring_row,pos,atom_id);
            INSERT INTO ud2_ring_bias_atoms VALUES (2,0,3),(2,1,1),(2,4,0),(2,3,2),(2,2,4);
        """)
    (mol,) = load(path)
    assert [r[0] for r in mol.anchors] == [0, 1, 0]
    assert mol.rings == [((3, 1, 4, 2, 0), (1, 1, 1, 0, 0, 2, 1))]
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO ud2_ring_bias_atoms VALUES (2,0,4)")
    with pytest.raises(ValueError, match="ring position"):
        load(path)
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE ud2_ring_bias")
    with pytest.raises(ValueError, match="incomplete ring"):
        load(path)


def test_unnamed_ligand_matches_empty_title_only(tmp_path, tyk2):
    path = tmp_path / "poses.sqlite"
    (mol,) = load(tyk2 / "ligand_ejm42_enriched.dms")
    assert mol.name == ""
    xyz = " ".join(["1 2 3"] * mol.size)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE selected_poses(name,rank,xyz)")
        db.execute("INSERT INTO selected_poses VALUES ('ligand_ejm42_enriched',0,?)", (xyz,))
    assert selected_poses(path, mol, 1) == []
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO selected_poses VALUES ('',0,?)", (xyz,))
    assert selected_poses(path, mol, 1) == [[(1, 2, 3)] * mol.size]


def test_selected_poses_preserve_names_and_rank(tmp_path):
    path = tmp_path / "poses.sqlite"
    ligand = Molecule(0, 0, 2, "ligand")
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE selected_poses(name,rank,xyz)")
        db.executemany("INSERT INTO selected_poses VALUES(?,?,?)",
                       [("ligand", 1, "1 2 3 4 5 6"), ("other", 0, "1 1 1"),
                        ("ligand", 0, "9 3 1 23 4 5")])
    assert selected_poses(path, ligand, 2) == [[(9, 3, 1), (23, 4, 5)], [(1, 2, 3), (4, 5, 6)]]
    with pytest.raises(ValueError, match="rank"):
        selected_poses(path, ligand, 1)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE selected_poses SET xyz='0 1 nan 3 4 5' WHERE rank=1")
    with pytest.raises(ValueError, match="numeric"):
        selected_poses(path, ligand, 2)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE selected_poses SET xyz='0 1 2 3' WHERE rank=1")
    with pytest.raises(ValueError, match="atom count"):
        selected_poses(path, ligand, 2)
