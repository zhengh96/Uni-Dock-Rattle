import shutil
import sqlite3
from contextlib import closing

import pytest

from bench.ff_sources import merged_copy
from ud2.config import resolve
from ud2.dms import InconsistentTypes, load
from ud2.forcefield import prepare, read


@pytest.mark.parametrize("merged", [False, True])
def test_force_field_sources_follow_the_dms_layout_even_for_one_ligand(tyk2, tmp_path, merged):
    ligand = tmp_path / "input.dms"
    receptor = tyk2 / "receptor_enriched.dms"
    source = tyk2 / "ligand_ejm42_enriched.dms"
    if merged:
        merged_copy(source, ligand)
    else:
        shutil.copyfile(source, ligand)
    overrides = []
    for source, charge in [(ligand, 0.125), (receptor, -0.25)]:
        path = tmp_path / ("override-" + source.name)
        shutil.copyfile(source, path)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE particle SET charge=? WHERE id=0", (charge,))
        overrides.append(path)
    cfg = resolve(dict(
        Inputs=dict(ligand_dms_full=ligand, receptor_dms_full=receptor),
        Outputs=dict(dir=tmp_path), Settings=dict(task="score", center_x=0, center_y=0, center_z=0,
                                                 size_x=20, size_y=20, size_z=20),
        Advanced=dict(ligand_dms=overrides[0], protein_dms=overrides[1])))
    ligands = load(ligand)
    with pytest.warns(InconsistentTypes):
        rec, = load(receptor, receptor=True, strict=False)
    charges = (ligands[0].atoms[0].charge, rec.atoms[0].charge)
    assert charges[0] != 0.125 and charges[1] != -0.25
    protein, params = prepare(cfg, ligands, rec)
    actual = (params[0].atoms[0][0], protein[0][0])
    assert actual == (charges if merged else (0.125, -0.25))


def test_valid_field_and_constant_offset(tyk2):
    ligand = tyk2 / "ligand_ejm42_enriched.dms"
    field = read(ligand, load(ligand))[0]
    assert [len(x) for x in [field.atoms, field.pairs, field.stretches, field.bends, field.torsions]] == [
        35, 73, 36, 58, 94]
    assert sum(sum(t[6:]) for t in field.torsions) == pytest.approx(-224.368333332, abs=1e-9)


@pytest.mark.parametrize("mutation", [
    "DELETE FROM angle_harm_term WHERE rowid = (SELECT min(rowid) FROM angle_harm_term)",
    "DELETE FROM stretch_harm_param WHERE id=0",
    "UPDATE particle SET nbtype=-1 WHERE id=5",
    "DELETE FROM pair_12_6_es_term",
    "DELETE FROM dihedral_trig_term",
    "UPDATE nonbonded_param SET epsilon=-1 WHERE id=0",
    "UPDATE pair_12_6_es_term SET p1=91",
])
def test_malformed_field_cannot_be_used(tmp_path, mutation, tyk2):
    ligand = tyk2 / "ligand_ejm42_enriched.dms"
    mol = load(ligand)
    path = tmp_path / "mutant.dms"
    shutil.copyfile(ligand, path)
    with sqlite3.connect(path) as db:
        db.execute(mutation)
    with pytest.raises(ValueError):
        read(path, mol)
