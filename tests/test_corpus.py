from contextlib import closing
import sqlite3

import pytest
from rdkit import Chem

from bench.corpus import match_atoms, unique, validate_ligand
from bench.prepare import SCHEMA, append, load_annotations


def sample():
    mol = Chem.MolFromSmiles("CCCO")
    conf = Chem.Conformer(4)
    for i in range(4):
        conf.SetAtomPosition(i, (i, i % 2, i % 3))
    mol.AddConformer(conf)
    return mol, dict(atoms=[[i, i % 2, i % 3, t, 20, 0.1] for i, t in enumerate([2, 2, 3, 11])],
                     torsions=[[[0, 1, 2, 3], 89., [[-180., 180.]], [3]]], root_atoms=[0, 1])


def test_corrupt_or_ambiguous_archive_rejected():
    mol, ligand = sample()
    with pytest.raises(ValueError, match="duplicate"):
        unique([("A", 1), ("A", 2)])
    with pytest.raises(ValueError, match="discrepancy"):
        match_atoms(ligand["atoms"], [(0, 0, 0)] * 4, [6, 6, 6, 8])
    ligand["torsions"][0][0] = [0, 2, 1, 3]
    with pytest.raises(ValueError, match="bonded path"):
        validate_ligand(ligand, mol)


def test_merged_global_indices_and_output_identity(upstream):
    annotations = load_annotations(upstream)
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        offset = 0
        for i in range(2):
            offset = append(db, annotations, i, f"mol{i:06d}", offset, *sample())
        assert offset == 8
        assert db.execute("SELECT * FROM ud2_torsions WHERE molecule_id=1").fetchall() == [
            (0, 1, 4, 5, 6, 7, 89., "7")]
        assert db.execute("SELECT * FROM ud2_root_atoms WHERE molecule_id=1").fetchall() == [(4, 1), (5, 1)]
        assert db.execute("SELECT * FROM ud2_metadata ORDER BY molecule_id").fetchall() == [
            (0, "original_name", "mol000000"), (1, "original_name", "mol000001")]
