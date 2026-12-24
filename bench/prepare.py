"""Produce identical, label-blinded Vina DMS inputs for the two independent binaries."""

import argparse
from contextlib import closing
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import sqlite3

from rdkit import Chem, rdBase

from bench.corpus import (DOCK, ROOT, SCREENS, SHA, archive, centers, load_json, match_receptor,
                          screen_data, smiles, structures, validate_ligand)


ANNOTATIONS = "3981d024606ccb475637b9bc48e030a59637ee8499126923d645199fd6ca9686"
SCHEMA = """
CREATE TABLE particle(id INTEGER PRIMARY KEY, anum INTEGER, x REAL, y REAL, z REAL, charge REAL);
CREATE TABLE bond(p0 INTEGER, p1 INTEGER, [order] INTEGER);
CREATE TABLE ud2_molecules(molecule_id INTEGER PRIMARY KEY, mol_name TEXT,
                           atom_offset INTEGER, natom INTEGER);
CREATE TABLE ud2_metadata(molecule_id INTEGER, key TEXT, value TEXT, PRIMARY KEY(molecule_id, key));
CREATE TABLE ud2_atom_props(atom_id INTEGER PRIMARY KEY, molecule_id INTEGER, vina_type INTEGER, ff_type INTEGER);
CREATE TABLE ud2_root_atoms(atom_id INTEGER, molecule_id INTEGER);
CREATE TABLE ud2_torsions(torsion_id INTEGER, molecule_id INTEGER, atom_i INTEGER, atom_j INTEGER,
                          atom_k INTEGER, atom_l INTEGER, dihedral_value REAL, mobile_atoms TEXT);
CREATE TABLE ud2_torsion_ranges(torsion_id INTEGER, molecule_id INTEGER, range_lo REAL, range_hi REAL);
CREATE TABLE ud2_formal_charges(atom_id INTEGER, molecule_id INTEGER, formal_charge INTEGER);
CREATE TABLE ud2_atom_aromatic(atom_id INTEGER);
CREATE TABLE ud2_torsion_penalties(atom_i INTEGER, atom_j INTEGER, atom_k INTEGER, atom_l INTEGER,
                                   kind INTEGER, tolerance REAL, weight_share REAL, class_name TEXT);
CREATE INDEX bond_start ON bond(p0);
CREATE INDEX aromatic_id ON ud2_atom_aromatic(atom_id);
CREATE INDEX penalty_axis ON ud2_torsion_penalties(atom_j);
CREATE INDEX formal_id ON ud2_formal_charges(atom_id);
"""


def load_annotations(upstream):
    # Only the public RDKit annotation functions are used, offline, before either run.
    path = upstream / "unidock/unidock_processing/ligand_topology/scoring_annotations.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != ANNOTATIONS:
        raise ValueError("unrecognized annotation module")
    spec = importlib.util.spec_from_file_location("scoring_annotations", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def store(db, path):
    db.commit()
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError(f"corrupt database {path}")
    data = db.serialize()
    with path.open("xb") as stream:
        stream.write(data)
    return hashlib.sha256(data).hexdigest()


def receptor_db(raw, atoms, path):
    match_receptor(raw, atoms)
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(raw)
        db.execute("CREATE TABLE ud2_atom_props(atom_id INTEGER PRIMARY KEY, vina_type INTEGER, ff_type INTEGER)")
        db.executemany("INSERT INTO ud2_atom_props VALUES(?,?,?)",
                       ((i, a[3], a[4]) for i, a in enumerate(atoms)))
        return store(db, path)


def append(db, annotations, index, name, offset, mol, ligand):
    validate_ligand(ligand, mol)
    db.execute("INSERT INTO ud2_molecules VALUES(?,?,?,?)", (index, name, offset, mol.GetNumAtoms()))
    db.execute("INSERT INTO ud2_metadata VALUES(?, 'original_name', ?)", (index, name))
    for i, (atom, row) in enumerate(zip(mol.GetAtoms(), ligand["atoms"], strict=True), offset):
        db.execute("INSERT INTO particle VALUES(?,?,?,?,?,?)", (i, atom.GetAtomicNum(), *row[:3], row[5]))
        db.execute("INSERT INTO ud2_atom_props VALUES(?,?,?,?)", (i, index, row[3], row[4]))
        db.execute("INSERT INTO ud2_formal_charges VALUES(?,?,?)", (i, index, atom.GetFormalCharge()))
    kekule = Chem.Mol(mol)
    Chem.Kekulize(kekule)
    for bond in kekule.GetBonds():
        order = bond.GetBondTypeAsDouble()
        if order not in (1, 2, 3):
            raise ValueError(f"unexpected bond order {order}")
        db.execute("INSERT INTO bond VALUES(?,?,?)",
                   (offset + bond.GetBeginAtomIdx(), offset + bond.GetEndAtomIdx(), int(order)))
    db.executemany("INSERT INTO ud2_root_atoms VALUES(?,?)",
                   ((offset + i, index) for i in ligand["root_atoms"]))
    for tid, (indices, angle, ranges, mobile, *_) in enumerate(ligand["torsions"]):
        csv = ",".join(str(offset + i) for i in mobile)
        db.execute("INSERT INTO ud2_torsions VALUES(?,?,?,?,?,?,?,?)",
                   (tid, index, *(offset + i for i in indices), angle, csv))
        db.executemany("INSERT INTO ud2_torsion_ranges VALUES(?,?,?,?)",
                       ((tid, index, lo, hi) for lo, hi in ranges))
    db.executemany("INSERT INTO ud2_atom_aromatic VALUES(?)",
                   ((offset + i,) for i in annotations.aromatic_atom_ids(mol)))
    for i, j, k, l, *extra in annotations.torsion_penalty_rows(mol):
        db.execute("INSERT INTO ud2_torsion_penalties VALUES(?,?,?,?,?,?,?,?)",
                   (offset + i, offset + j, offset + k, offset + l, *extra))
    return offset + mol.GetNumAtoms()


def write_inputs(z, source, rec, entries, annotations, dest, grid):
    dest.mkdir(parents=True, exist_ok=False)
    raw = z.read(source + "unidock2_protein/receptor_parameterized.dms")
    rec_hash = receptor_db(raw, rec, dest / "receptor.dms")
    keys = {}
    offset = 0
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        for i, (original, mol, ligand, label) in enumerate(entries):
            name = f"mol{i:06d}"
            keys[name] = dict(original=original, label=label, structure=smiles(mol))
            offset = append(db, annotations, i, name, offset, mol, ligand)
        lig_hash = store(db, dest / "ligand.dms")
    (dest / "grid.json").write_text(json.dumps(grid, sort_keys=True, allow_nan=False))
    return dict(molecules=keys, receptor=rec_hash, ligand=lig_hash, grid=grid)


def prepare_screen(z, target, annotations, dest):
    source = f"{ROOT}virtual_screening/{target}/"
    entries = []
    receptor = None
    for label in ("actives", "inactives"):
        data, rec, mols = screen_data(z, target, label)
        if receptor is not None and rec != receptor:
            raise ValueError("different receptors between labels")
        receptor = rec
        entries.extend((name, mols[name], data[name], label) for name in sorted(data))
    random.Random(294305).shuffle(entries)
    return write_inputs(z, source, receptor, entries, annotations, dest,
                        load_json(z, source + "docking_grid.json"))


def prepare_dock(z, group, pdb, center, annotations, dest):
    source = f"{ROOT}molecular_docking/{group}/{pdb}/"
    data = load_json(z, source + f"unidock2_protein/{pdb}_unidock2.json")
    data.pop("score")
    rec = data.pop("receptor")
    mols = structures(z, source + "ligand_prepared.sdf")
    if len(data) != 1 or set(mols) != set(data):
        raise ValueError(f"{pdb} ligand identifier mismatch")
    name, ligand = next(iter(data.items()))
    grid = dict(zip(("center_x", "center_y", "center_z"), center, strict=True),
                size_x=25, size_y=25, size_z=25)
    item = write_inputs(z, source, rec, [(name, mols[name], ligand, None)], annotations, dest, grid)
    item["crystal"] = source + f"{pdb}_ligand.sdf"
    item["crystal_sha256"] = hashlib.sha256(z.read(item["crystal"])).hexdigest()
    return item


def prepare(args):
    annotations = load_annotations(args.upstream)
    args.dest.mkdir(parents=True, exist_ok=False)
    report = dict(archive=SHA, annotations=ANNOTATIONS, rdkit=rdBase.rdkitVersion,
                  sqlite=sqlite3.sqlite_version, systems={}, errors={})
    with archive(args.archive) as z:
        for group in args.groups:
            systems = centers(z, group) if group in DOCK else {group: None}
            for target, center in systems.items():
                if args.only and target not in args.only:
                    continue
                key = group + "/" + target if group in DOCK else group
                path = args.dest / "inputs" / key
                try:
                    if group in DOCK:
                        item = prepare_dock(z, group, target, center, annotations, path)
                    else:
                        item = prepare_screen(z, target, annotations, path)
                    report["systems"][key] = item
                except (ValueError, KeyError, sqlite3.Error, RuntimeError) as exc:
                    report["errors"][key] = str(exc)
                    print(key, exc, flush=True)
    found = {key.split("/")[-1] for field in ("systems", "errors") for key in report[field]}
    for target in set(args.only or ()) - found:
        report["errors"][target] = "requested identifier absent"
    (args.dest / "evaluation.json").write_text(json.dumps(report, sort_keys=True, allow_nan=False))
    print(len(report["systems"]), "prepared,", len(report["errors"]), "errors")
    if report["errors"] or not report["systems"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--upstream", type=Path, default=Path("../upstream"))
    parser.add_argument("--groups", nargs="+", choices=DOCK + SCREENS, default=DOCK + SCREENS)
    parser.add_argument("--only", nargs="+")
    prepare(parser.parse_args())
