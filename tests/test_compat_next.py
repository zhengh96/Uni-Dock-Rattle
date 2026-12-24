"""The second ligand can lack a nonbonded type without disabling its neighbors."""
from contextlib import closing
from dataclasses import replace
import io
from pathlib import Path
import shutil
import sqlite3
from subprocess import CompletedProcess

import pytest
from rdkit import Chem


def merged(tyk2, path):
    """Extend the reference reader's rigid TYK2 control to three named copies."""
    shutil.copyfile(tyk2/"ligand_ejm42_enriched.dms", path)
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("SELECT COUNT(*) FROM particle").fetchone() == (35,)
        db.executescript("""
            DROP TABLE ud2_torsions;
            DROP TABLE ud2_torsion_ranges;
            CREATE TABLE ud2_torsions(torsion_id, molecule_id, atom_i, atom_j, atom_k, atom_l,
                                      dihedral_value, mobile_atoms);
            CREATE TABLE ud2_molecules(molecule_id INTEGER PRIMARY KEY, mol_name, atom_offset, natom);
            CREATE TABLE ud2_metadata(molecule_id INTEGER, key TEXT, value TEXT);
            CREATE TABLE props AS SELECT atom_id, 0 AS molecule_id, vina_type, ff_type FROM ud2_atom_props;
            DROP TABLE ud2_atom_props;
            ALTER TABLE props RENAME TO ud2_atom_props;
            ALTER TABLE ud2_root_atoms ADD COLUMN molecule_id INTEGER DEFAULT 0;
        """)
        for key in range(3):
            name = f"lig_{key}"
            offset = 35 * key
            db.execute("INSERT INTO ud2_molecules VALUES (?,?,?,35)", (key, name, offset))
            db.execute("INSERT INTO ud2_metadata VALUES (?, 'original_name', ?)", (key, name))
            if not key:
                continue
            for table, ids in (
                ("particle", ("id",)), ("bond", ("p0", "p1")), ("exclusion", ("p0", "p1")),
                ("stretch_harm_term", ("p0", "p1")), ("pair_12_6_es_term", ("p0", "p1")),
                ("angle_harm_term", ("p0", "p1", "p2")),
                ("dihedral_trig_term", ("p0", "p1", "p2", "p3")),
                ("ud2_atom_props", ("atom_id",)), ("ud2_root_atoms", ("atom_id",)),
            ):
                db.execute(f"CREATE TEMP TABLE copy AS SELECT * FROM {table} WHERE {ids[0]} < 35")
                for column in ids:
                    db.execute(f"UPDATE copy SET {column}={column}+?", (offset,))
                if table.startswith("ud2_"):
                    db.execute("UPDATE copy SET molecule_id=?", (key,))
                db.execute(f"INSERT INTO {table} SELECT * FROM copy")
                db.execute("DROP TABLE copy")
    return path


def remove_type(path, atom=35):
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("UPDATE particle SET nbtype=9999 WHERE id=?", (atom,)).rowcount == 1


def exercise(pipeline, tyk2, root):
    """Explicit cross-check using one imported CPU package per process."""
    root.mkdir()
    complete = merged(tyk2, root/"base.dms")
    for variant in ("complete", "mixed", "vina"):
        (root/variant).mkdir()
        path = root/variant/"batch.dms"
        shutil.copyfile(complete, path)
        if variant == "mixed":
            remove_type(path)
        if variant == "vina":
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("DELETE FROM nonbonded_param")
        for task, steps in (("score", 0), ("screen", 0 if variant == "vina" else 100)):
            out = root/f"{variant}-{task}"
            out.mkdir()
            pipeline.run_docking_pipeline(
                str(path), str(tyk2/"receptor_enriched.dms"), str(out), -4.557, 25.138, -30.585,
                22., 22., 22., task=task, search_mode="free", exhaustiveness=4, mc_steps=1,
                opt_steps=0, refine_steps=1, seed=42, num_pose=1, ff_minimize_steps=steps)
            sdf, = out.glob("*.sdf")
            assert sdf.name == "batch_1.sdf"
            rows = list(Chem.SDMolSupplier(str(sdf), sanitize=False, removeHs=False))
            assert len(rows) == 3
            for i, mol in enumerate(rows):
                name = f"lig_{i}"
                assert mol.GetNumAtoms() == 35 and mol.GetProp("_Name") == name
                assert mol.GetProp("ud2_molecule_name") == name and mol.GetIntProp("ud2_pose_index") == 0
                expected = variant != "vina" and not (variant == "mixed" and i == 1)
                for field in ("ff_total_energy", "ff_intra_ligand_energy", "ff_interaction_energy"):
                    assert bool(mol.HasProp(field)) == expected, (variant, task, name, field)
                assert bool(mol.HasProp("opt_ff_vina_affinity_score")) == (expected and steps > 0)
    for task in ("score", "screen"):
        def records(kind):
            chunks = (root/f"{kind}-{task}/batch_1.sdf").read_bytes().split(b"$$$$\n")
            assert len(chunks) == 4 and not chunks[-1]
            return chunks[:3]
        active, plain = records("complete"), records("vina")
        assert records("mixed") == [active[0], plain[1], active[2]]


@pytest.mark.parametrize("steps", [0, 100])
def test_merged_missing_type_preserves_neighbors(tyk2, tmp_path, steps):
    from types import SimpleNamespace
    from ud2.dms import load, InconsistentTypes
    from ud2.forcefield import prepare

    path = merged(tyk2, tmp_path/"batch.dms")
    receptor = tyk2/"receptor_enriched.dms"
    cfg = SimpleNamespace(ligand=path, receptor=receptor, ff_steps=steps, ff_mode=0,
                          fixed=False, constrained=[])
    with pytest.warns(InconsistentTypes):
        rec, = load(receptor, receptor=True, strict=False)
    ligands = load(path)
    complete = prepare(cfg, ligands, rec)
    assert list(complete[1]) == [0, 1, 2]
    remove_type(path)
    with pytest.warns(UserWarning, match="ligand 1.*Vina"):
        atoms, params = prepare(cfg, ligands, rec)
    assert atoms == complete[0]
    assert params == {i: complete[1][i] for i in (0, 2)}


def config(tyk2, tmp_path):
    from ud2.config import resolve
    path = merged(tyk2, tmp_path/"batch.dms")
    return resolve(dict(
        Inputs=dict(ligand_dms_full=path, receptor_dms_full=tyk2/"receptor_enriched.dms"),
        Hardware=dict(ncpu=1), Outputs=dict(dir=tmp_path/"out"),
        Settings=dict(task="screen", search_mode="free", center_x=-4.557, center_y=25.138,
                      center_z=-30.585, size_x=22, size_y=22, size_z=22),
        Advanced=dict(seed=42, exhaustiveness=4, mc_steps=1, opt_steps=-1, refine_steps=1,
                      num_pose=1, ff_minimize_steps=100, cluster_atom_indices=[[1], [2], [3]])))


def test_split_keeps_ids_budget_masks_and_atomic_publication(tyk2, tmp_path, monkeypatch):
    from ud2 import runner
    cfg = config(tyk2, tmp_path)
    remove_type(cfg.ligand)
    cfg.output.mkdir()
    old = cfg.output/"batch_1.sdf"
    old.write_bytes(b"previous")
    seen = []
    def run(command, *, input, **kwargs):
        header = input.splitlines()[0].split()
        seen.append((header[:7], header[-3:], "\nFF1 100 0 " in input))
        return CompletedProcess(command, 2 if len(seen) == 3 else 0, "", "injected failure")
    monkeypatch.setattr(runner.subprocess, "run", run)
    with pytest.warns(UserWarning) as warnings, pytest.raises(RuntimeError, match="injected"):
        runner.execute(cfg, binary=Path(__file__))
    assert any("ligand 1" in str(item.message) and "Vina" in str(item.message) for item in warnings)
    assert seen == [
        (["DOCK3", "1", "42", "4", "1", "20", "1"], [str(i), "1", str(i+1)], i != 1)
        for i in range(3)]
    assert list(cfg.output.iterdir()) == [old] and old.read_bytes() == b"previous"


@pytest.mark.parametrize("change", [
    "UPDATE particle SET nbtype=9999 WHERE id IN (0,70)",
    "UPDATE particle SET nbtype=9999",
    "UPDATE particle SET nbtype=-1 WHERE id=36",
    "UPDATE particle SET nbtype=-1 WHERE id>35 AND id<70",
    "UPDATE particle SET nbtype=-2 WHERE id>=35 AND id<70",
    "UPDATE exclusion SET p1=p0 WHERE p0=35",
    "UPDATE nonbonded_param SET sigma=NULL, epsilon=NULL WHERE id=(SELECT nbtype FROM particle WHERE id=5)",
    "DELETE FROM stretch_harm_term WHERE p0=42 AND p1=43",
    "UPDATE dihedral_trig_term SET p2=0 WHERE p0>=35 AND p0<70",
])
def test_incomplete_batch_or_invalid_term_is_not_reclassified(tyk2, tmp_path, change):
    from ud2 import forcefield
    from ud2.dms import load, InconsistentTypes
    cfg = config(tyk2, tmp_path)
    remove_type(cfg.ligand)
    with closing(sqlite3.connect(cfg.ligand)) as db, db:
        assert db.execute(change).rowcount > 0
    with pytest.warns(InconsistentTypes):
        rec, = load(cfg.receptor, receptor=True, strict=False)
    with pytest.raises(ValueError):
        forcefield.prepare(cfg, load(cfg.ligand), rec)


@pytest.mark.parametrize("invalid", ["neighbor", "receptor", "partial_receptor"])
def test_invalid_other_field_cannot_disappear(tyk2, tmp_path, invalid):
    from ud2 import forcefield
    from ud2.dms import load, InconsistentTypes
    cfg = config(tyk2, tmp_path)
    remove_type(cfg.ligand)
    local = tmp_path/"receptor.dms"
    shutil.copyfile(cfg.receptor, local)
    cfg = replace(cfg, receptor=local)
    if invalid == "neighbor":
        with closing(sqlite3.connect(cfg.ligand)) as db, db:
            assert db.execute("DELETE FROM stretch_harm_term WHERE p0>=70").rowcount > 0
    elif invalid == "receptor":
        with closing(sqlite3.connect(local)) as db, db:
            db.execute("DELETE FROM nonbonded_param")
    else:
        remove_type(local, 0)
    with pytest.warns(InconsistentTypes):
        rec, = load(local, receptor=True, strict=False)
    with pytest.raises(ValueError):
        forcefield.prepare(cfg, load(cfg.ligand), rec)


@pytest.mark.parametrize("missing", ["one", "all"])
@pytest.mark.parametrize("indices", [[[], [35], []], [[], [-1], []], [[], [True], []], [[], []]])
def test_missing_field_cannot_hide_invalid_frozen_atoms(tyk2, tmp_path, missing, indices):
    from ud2 import forcefield
    from ud2.dms import load, InconsistentTypes
    cfg = replace(config(tyk2, tmp_path), constrained=indices, ff_mode=1)
    with closing(sqlite3.connect(cfg.ligand)) as db, db:
        stop = 36 if missing == "one" else 70
        db.execute("UPDATE particle SET nbtype=9999 WHERE id>=35 AND id<?", (stop,))
    with pytest.warns(InconsistentTypes):
        rec, = load(cfg.receptor, receptor=True, strict=False)
    with pytest.raises(ValueError, match="frozen atom|constraint lists"):
        forcefield.prepare(cfg, load(cfg.ligand), rec)


@pytest.mark.parametrize("kind", [-1, 9999])
def test_untyped_ligand_can_keep_vina_exclusions(tyk2, tmp_path, kind):
    from ud2 import forcefield
    from ud2.dms import load, InconsistentTypes

    cfg = replace(config(tyk2, tmp_path), ff_steps=0)
    with closing(sqlite3.connect(cfg.ligand)) as db, db:
        db.execute("UPDATE particle SET nbtype=? WHERE id>=35 AND id<70", (kind,))
        for table in ("stretch_harm_term", "angle_harm_term", "dihedral_trig_term",
                      "pair_12_6_es_term"):
            db.execute(f"DELETE FROM {table} WHERE p0>=35 AND p0<70")
    with pytest.warns(InconsistentTypes):
        rec, = load(cfg.receptor, receptor=True, strict=False)
    ligands = load(cfg.ligand)
    exclusions = ligands[1].exclusions.copy()
    assert exclusions
    with pytest.warns(UserWarning, match="ligand 1.*Vina"):
        _, fields = forcefield.prepare(cfg, ligands, rec)
    assert list(fields) == [0, 2]
    assert ligands[1].exclusions == exclusions


@pytest.mark.parametrize("terms", ["complete", "absent", "cross", "incomplete"])
def test_all_types_missing_still_checks_terms(tyk2, tmp_path, terms):
    from ud2 import forcefield
    from ud2.dms import load, InconsistentTypes
    cfg = replace(config(tyk2, tmp_path), constrained=[[3], [34], [5]], ff_mode=1)
    with closing(sqlite3.connect(cfg.ligand)) as db, db:
        db.execute("UPDATE particle SET nbtype=9999 WHERE id>=35 AND id<70")
        if terms == "cross":
            assert db.execute("UPDATE dihedral_trig_term SET p2=0 WHERE p0>=35 AND p0<70").rowcount
        if terms == "incomplete":
            assert db.execute("DELETE FROM stretch_harm_term WHERE p0=42 AND p1=43").rowcount
        if terms == "absent":
            for table in ("stretch_harm_term", "angle_harm_term", "dihedral_trig_term",
                          "pair_12_6_es_term", "exclusion"):
                db.execute(f"DELETE FROM {table} WHERE p0>=35 AND p0<70")
    with pytest.warns(InconsistentTypes):
        rec, = load(cfg.receptor, receptor=True, strict=False)
    mol = load(cfg.ligand)
    if terms in ("cross", "incomplete"):
        with pytest.raises(ValueError, match="outside molecule|harmonic terms"):
            forcefield.prepare(cfg, mol, rec)
    else:
        with pytest.warns(UserWarning, match="ligand 1.*Vina"):
            _, fields = forcefield.prepare(cfg, mol, rec)
        assert list(fields) == [0, 2]
        assert (fields[0].frozen, fields[2].frozen) == ({3}, {5})


def test_standalone_negative_sentinel_keeps_vina_only_scoring(tyk2, tmp_path):
    from ud2.dms import load
    from ud2.forcefield import read
    path = tmp_path/"single.dms"
    shutil.copyfile(tyk2/"ligand_ejm42_enriched.dms", path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE particle SET nbtype=-1")
    assert read(path, load(path)) == {}


@pytest.mark.parametrize("expected,line", [
    (True, "none\n"),
    (False, "ff 1 2 3 4 5\nterms\n"),
])
def test_report_requires_the_expected_field(tyk2, tmp_path, expected, line):
    from ud2.output import forcefield
    cfg = config(tyk2, tmp_path)
    with pytest.raises(ValueError, match="force field"):
        forcefield(Chem.MolFromSmiles("C"), io.StringIO(line), cfg, 1, expected=expected)


if __name__ == "__main__":
    import sys
    import pipeline
    if not __debug__:
        raise RuntimeError("enabled assertions required")
    print(pipeline.__file__, flush=True)
    exercise(pipeline, Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
