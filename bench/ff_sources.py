"""Check FF routing through one staged CLI using a one-row merged TYK2 input."""

import argparse
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
import subprocess

from rdkit import Chem
import yaml


def merged_copy(ligand, output):
    shutil.copyfile(ligand, output)
    with closing(sqlite3.connect(output)) as db, db:
        db.execute("CREATE TABLE ud2_molecules(molecule_id INTEGER, mol_name TEXT, "
                   "atom_offset INTEGER, natom INTEGER)")
        db.execute("INSERT INTO ud2_molecules VALUES (0, 'ligand_0', 0, 35)")
        for name in ("ud2_atom_props", "ud2_root_atoms", "ud2_torsions", "ud2_torsion_ranges"):
            db.execute(f"ALTER TABLE {name} ADD COLUMN molecule_id INTEGER DEFAULT 0")


def score(exe, path, receptor, override, work):
    work.mkdir()
    cfg = dict(Inputs=dict(ligand_dms_full=str(path), receptor_dms_full=str(receptor)),
               Hardware=dict(ncpu=1), Outputs=dict(dir="out"),
               Settings=dict(task="score", center_x=-4.557, center_y=25.138, center_z=-30.585,
                             size_x=22, size_y=22, size_z=22),
               Advanced=dict(seed=12345, **override))
    (work / "input.yaml").write_text(yaml.safe_dump(cfg))
    with (work / "console.log").open("wb") as log:
        subprocess.run([exe, "input.yaml"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=60)
    sdf, = (work / "out").glob("*.sdf")
    mol, = Chem.SDMolSupplier(str(sdf), sanitize=False, removeHs=False)
    if mol is None or mol.GetNumAtoms() != 35:
        raise ValueError("invalid fixed pose")
    values = {key: float(mol.GetProp(key)) for key in
              ("ff_total_energy", "ff_interaction_energy", "vina_pose_score", "vina_affinity_score")}
    if not all(map(math.isfinite, values.values())):
        raise ValueError("nonfinite energy")
    return values


def run(exe, fixture, work):
    work.mkdir(parents=True, exist_ok=False)
    ligand = fixture / "ligand_ejm42_enriched.dms"
    receptor = fixture / "receptor_enriched.dms"
    merged = work / "merged.dms"
    merged_copy(ligand, merged)
    changed = {}
    for key, source in (("ligand_dms", ligand), ("protein_dms", receptor)):
        copy = work / (key + ".dms")
        shutil.copyfile(source, copy)
        with closing(sqlite3.connect(copy)) as db, db:
            db.execute("UPDATE particle SET charge=0")
        changed[key] = str(copy)
    results = {}
    for kind, path in (("single", ligand), ("merged", merged)):
        control = score(exe, path, receptor, {}, work / kind)
        results[kind] = control
        for key, value in changed.items():
            label = kind + "-" + key
            alt = score(exe, path, receptor, {key: value}, work / label)
            results[label] = alt
            if any(alt[k] != control[k] for k in ("vina_pose_score", "vina_affinity_score")):
                raise ValueError(f"force-field override changed Vina scores for {label}")
            if kind == "merged" and alt != control:
                raise ValueError(f"merged input used {key} override")
            if kind == "single" and alt["ff_interaction_energy"] == control["ff_interaction_energy"]:
                raise ValueError(f"single input ignored {key} override")
    reference = Path(__file__).resolve().parents[1] / "evidence/ff-source-reference.json"
    expected = json.loads(reference.read_text())["cases"]
    for label, actual in results.items():
        if actual != expected[label]:
            raise ValueError(f"{label} differs from reference printed scores: {actual}")
    report = dict(executable=hashlib.sha256(exe.read_bytes()).hexdigest(), cases=results)
    manifest = exe.parent.parent / "manifest.json"
    if manifest.is_file():
        report["manifest"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    (work / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("executable", "fixture", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.executable.resolve(strict=True), args.fixture.resolve(strict=True), args.output.resolve())
