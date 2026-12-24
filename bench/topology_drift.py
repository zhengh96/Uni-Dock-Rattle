"""Perturb initialization only. The selected coordinates and chemical graph remain fixed."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

import numpy as np
from rdkit import Chem
import yaml

from bench.compare_fixed import FIELDS
from bench.run import digest, save
from ud2.dms import load, selected_poses


def disagreements(mol, xyz):
    pos = np.asarray(xyz)
    result = []
    for i, atom in enumerate(mol.atoms):
        if atom.kind not in (5, 7, 9, 11, 20):
            continue
        lengths = np.linalg.norm(pos - pos[i], axis=1)
        bonds = [j if k == i else k for j, k, _ in mol.bonds if i in (j, k)]
        expected_h = sorted(j for j in bonds if mol.atoms[j].kind == 0)
        near_h = [j for j, a in enumerate(mol.atoms) if a.kind == 0 and lengths[j] < 1.3]
        heavy = [j for j in bonds if mol.atoms[j].kind != 0]
        nearest = [j for j, a in enumerate(mol.atoms) if a.kind != 0 and j != i and lengths[j] < 2.0]
        by_distance = lambda j: (lengths[j], j)
        x = min(heavy, key=by_distance, default=None)
        inferred_x = min(nearest, key=by_distance, default=None)
        if near_h != expected_h or x != inferred_x:
            result.append(dict(donor=i, bonded_h=expected_h, inferred_h=near_h,
                               bonded_x=x, inferred_x=inferred_x))
    return result


def perturb(binary, source, dest, case):
    dest.mkdir(parents=True, exist_ok=False)
    cfg = yaml.safe_load((source / "input.yaml").read_text())
    original = Path(cfg["Inputs"]["ligand_dms_full"])
    fixed = Path(cfg["Inputs"]["selected_poses"])
    (mol,) = load(original)
    (xyz,) = selected_poses(fixed, mol, 1)
    altered = dest / "initial.dms"
    shutil.copyfile(original, altered)
    with sqlite3.connect(altered) as db:
        db.executemany("UPDATE particle SET x=?,y=?,z=? WHERE id=?",
                       ((*p, i) for i, p in enumerate(xyz)))
    (check,) = load(altered)
    before = disagreements(mol, [a.xyz for a in mol.atoms])
    for a, position in zip(mol.atoms, xyz, strict=True):
        a.xyz = position
    if check != mol:
        raise ValueError("perturbation changed molecular metadata")
    cfg["Inputs"]["ligand_dms_full"] = str(altered)
    (dest / "input.yaml").write_text(yaml.safe_dump(cfg))
    with (dest / "console.log").open("wb") as log:
        subprocess.run([binary, "input.yaml"], cwd=dest, stdout=log, stderr=log, check=True,
                       env=dict(os.environ, OMP_NUM_THREADS="1"), timeout=60)
    (sdf,) = (dest / "out").glob("*.sdf")
    (out,) = Chem.SDMolSupplier(str(sdf), sanitize=False, removeHs=False)
    if out is None or not np.allclose(out.GetConformer().GetPositions(), xyz, rtol=0.0, atol=0.0001):
        raise ValueError("external coordinates changed")
    new = {k: float(out.GetProp(k)) for k in FIELDS}
    field = "vina_pose_inter"
    return dict(original=case["baseline"][field], changed=new[field], computed=case["observed"][field],
                before=before, after=disagreements(check, xyz),
                changed_tags=[k for k in FIELDS if case["baseline"][k] != new[k]],
                input=digest(original), selected=digest(fixed))


def run(args):
    binary = args.reference.resolve(strict=True)
    prior = json.loads((args.fixed / "comparison.json").read_text())
    if prior["reference"] != digest(binary) or prior["errors"]:
        raise ValueError("incomplete experiment or changed reference")
    report = dict(reference=prior["reference"], comparison=digest(args.fixed / "comparison.json"),
                  build=prior["build"], cases={})
    dest = args.dest.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    for key, case in prior["cases"].items():
        report["cases"][key] = perturb(binary, args.fixed / key, dest / key, case)
    values = report["cases"].values()
    report["summary"] = dict(
        total=len(values),
        different_initial_topology=sum(bool(v["before"]) for v in values),
        different_final_topology=sum(bool(v["after"]) for v in values),
        changed_reference=sum(v["original"] != v["changed"] for v in values),
        above_0_001_before=sum(abs(v["original"] - v["computed"]) > 0.001 for v in values),
        above_0_001_after=sum(abs(v["changed"] - v["computed"]) > 0.001 for v in values),
        maximum_after=max(abs(v["changed"] - v["computed"]) for v in values),
    )
    save(report, dest / "drift.json")
    print(report["summary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path)
    parser.add_argument("fixed", type=Path)
    parser.add_argument("dest", type=Path)
    run(parser.parse_args())
