"""Read and audit the frozen Uni-Dock benchmark archive without extracting it."""

import argparse
import csv
from collections import Counter
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
from zipfile import ZipFile

from rdkit import Chem, rdBase


# 归档由用户提供，代码里不写下载地址，只用 SHA 核对内容
ENVIRONMENT = "UDR_CORPUS_ARCHIVE"
SHA = "d66549b1c8a44bc4a581c0bca0b0e7780e90bdaf9a49a902cacd68acede85ceb"
ROOT = "Uni-Dock-Benchmarks-Data/"
SCREENS = ("D4", "sigma2", "PPARG")
DOCK = ("Astex", "CASF2016", "PoseBuster")
ROSTERS = {
    "Astex": "eb71c0c7f0b93d1e1a178d662255d3b283cf4414189f16cb36bd2d8fb68ecf2c",
    "CASF2016": "de333b2b24929cc29144cef7eafc8bdbbf6cbc93dcace7454ca4d3c1d1c2939b",
    "PoseBuster": "f5f7c7dae85ecdf64b74554204ec1a68dfa6fbfb88ccfb5e2faa6c599922a663",
}


def check_roster(group, names):
    payload = "\n".join(sorted(names)).encode()
    if hashlib.sha256(payload).hexdigest() != ROSTERS.get(group):
        raise ValueError(f"redocking roster differs from the pinned archive for {group}")


def unique(items):
    result = {}
    for key, val in items:
        if key in result:
            raise ValueError(f"duplicate JSON key {key}")
        result[key] = val
    return result


def source(path):
    """Return the archive path from the argument or UDR_CORPUS_ARCHIVE, else stop."""
    if path is not None:
        return path
    if os.environ.get(ENVIRONMENT):
        return Path(os.environ[ENVIRONMENT])
    sys.exit(f"Supply the Uni-Dock benchmark archive as an argument or in {ENVIRONMENT}. "
             f"Its SHA-256 must be {SHA}. See docs/corpus.md.")


def archive(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA:
            raise ValueError("unexpected benchmark archive hash")
    return ZipFile(path)


def load_json(z, path):
    return json.loads(z.read(path), object_pairs_hook=unique)


def structures(z, path):
    result = {}
    with z.open(path) as stream:
        for i, mol in enumerate(Chem.ForwardSDMolSupplier(stream, removeHs=False)):
            if mol is None:
                raise ValueError(f"invalid SDF record {path} #{i}")
            name = mol.GetProp("_Name")
            if name in result:
                raise ValueError(f"repeated SDF name {name} in {path}")
            result[name] = mol
    if not result:
        raise ValueError(f"empty SDF {path}")
    return result


def smiles(mol):
    return Chem.MolToSmiles(Chem.RemoveHs(mol), canonical=True, isomericSmiles=True)


def match_atoms(atoms, positions, numbers):
    if len(atoms) != len(numbers) or not atoms:
        raise ValueError("atom count mismatch")
    maximum = 0
    for atom, position, number in zip(atoms, positions, numbers, strict=True):
        if not all(math.isfinite(x) for x in (*atom[:6], *position)):
            raise ValueError("nonfinite atom data")
        if atom[3] not in range(21) or (atom[3] == 0) != (number == 1):
            raise ValueError(f"Vina type {atom[3]} incompatible with Z={number}")
        maximum = max(maximum, *(abs(v - w) for v, w in zip(atom[:3], position, strict=True)))
    if maximum > 0.0001:
        raise ValueError(f"coordinate discrepancy {maximum} A")
    return maximum


def match_receptor(data, atoms):
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(data)
        rows = db.execute("select id,anum,x,y,z from particle order by id").fetchall()
        if any(i != r[0] for i, r in enumerate(rows)):
            raise ValueError("discontinuous atom indices")
        return match_atoms(atoms, [r[2:] for r in rows], [r[1] for r in rows])
    finally:
        db.close()


def validate_ligand(ligand, mol):
    n = mol.GetNumAtoms()
    err = match_atoms(ligand["atoms"], mol.GetConformer().GetPositions(),
                      [a.GetAtomicNum() for a in mol.GetAtoms()])
    for i in ligand["root_atoms"]:
        if i not in range(n):
            raise ValueError("root index outside molecule")
    for indices, angle, ranges, mobile, *_ in ligand["torsions"]:
        if len(set(indices)) != 4 or len(indices) != 4 or not math.isfinite(angle):
            raise ValueError("invalid torsion")
        if not all(i in range(n) for i in indices + mobile) or len(set(mobile)) != len(mobile):
            raise ValueError("invalid mobile or torsion atom indices")
        if not all(mol.GetBondBetweenAtoms(i, j) for i, j in zip(indices, indices[1:])):
            raise ValueError("torsion is not a bonded path")
        if any(not (math.isfinite(lo) and math.isfinite(hi) and lo < hi) for lo, hi in ranges):
            raise ValueError("invalid torsion interval")
    return err


def screen_data(z, target, label):
    path = f"{ROOT}virtual_screening/{target}/"
    data = load_json(z, path + f"unidock2_protein/{label}_unidock2.json")
    data.pop("score")
    receptor = data.pop("receptor")
    mols = structures(z, path + label + "_cleaned.sdf")
    if set(mols) != set(data):
        raise ValueError(f"{target} {label} SDF and JSON differ by {len(set(mols) ^ set(data))} IDs")
    return data, receptor, mols


def centers(z, group):
    raw = z.read(f"{ROOT}molecular_docking/{group}/pdb_center.csv")
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    return unique((name, list(map(float, xyz))) for name, *xyz in rows[1:] if name)


def audit(z):
    report = dict(sha256=SHA, entries=len(z.infolist()), rdkit=rdBase.rdkitVersion,
                  screening={}, docking={})
    by_target = {}
    for target in SCREENS:
        path = f"{ROOT}virtual_screening/{target}/"
        receptor = z.read(path + "unidock2_protein/receptor_parameterized.dms")
        identities = {}
        by_target[target] = identities
        group = report["screening"][target] = {}
        for label in ("actives", "inactives"):
            data, rec, mols = screen_data(z, target, label)
            rec_error = match_receptor(receptor, rec)
            err = max(validate_ligand(data[key], mol) for key, mol in mols.items())
            structures_by_name = {name: smiles(mol) for name, mol in mols.items()}
            identities[label] = structures_by_name
            counts = Counter(structures_by_name.values())
            raw = z.read(path + label + ".sdf")
            group[label] = dict(raw_records=raw.count(b"$$$$"), raw_sha256=hashlib.sha256(raw).hexdigest(),
                                prepared=len(mols), unique_isomeric_smiles=len(counts),
                                max_receptor_shift=rec_error, max_ligand_shift=err)
        group["conflicting_structures"] = len(set(identities["actives"].values()) &
                                              set(identities["inactives"].values()))
    overlap = report["D4_sigma2_overlap"] = {}
    for label in ("actives", "inactives"):
        a, b = by_target["D4"][label], by_target["sigma2"][label]
        shared = set(a) & set(b)
        overlap[label] = dict(shared_names=len(shared),
                              shared_names_same_structure=sum(a[k] == b[k] for k in shared),
                              common_structures=len(set(a.values()) & set(b.values())))
    for group in DOCK:
        root = f"{ROOT}molecular_docking/{group}/"
        names = sorted({n[len(root):].split("/")[0] for n in z.namelist()
                        if n.startswith(root) and "/unidock2_protein/" in n and n.endswith(".json")})
        grid = centers(z, group)
        check_roster(group, (f"{group}/{key}" for key in grid))
        report["docking"][group] = dict(centers=len(grid), prepared=len(names),
                                        absent_from_grid=sorted(set(names) - grid.keys()),
                                        missing_prepared=sorted(grid.keys() - set(names)))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path, nargs="?",
                        help=f"local archive path, default ${ENVIRONMENT}")
    args = parser.parse_args()
    with archive(source(args.archive)) as z:
        print(json.dumps(audit(z), indent=2, allow_nan=False))
