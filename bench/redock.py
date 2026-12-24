"""Measure symmetry-corrected heavy-atom RMSD without fitting in the protein frame."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

import numpy as np
from rdkit import Chem
from rdkit.Chem import rdMolAlign

from bench.corpus import DOCK, SHA, archive, smiles, structures, unique
from bench.run import digest, save, verify_protocol, verify_result


def graph(mol):
    atoms = [(a.GetAtomicNum(), a.GetFormalCharge()) for a in mol.GetAtoms()]
    bonds = sorted((min(b.GetBeginAtomIdx(), b.GetEndAtomIdx()), max(b.GetBeginAtomIdx(), b.GetEndAtomIdx()),
                    b.GetBondTypeAsDouble()) for b in mol.GetBonds())
    return atoms, bonds


def rmsd_metric():
    return dict(method="heavy-atom-rmsd-v2", sha256=digest(Path(__file__)))


def receptor_frame_rmsd(pose, crystal):
    # RemoveHs retains isotopes and stereo-defining hydrogens such as the imine H in 5SAK.
    moving, fixed = Chem.RemoveAllHs(pose), Chem.RemoveAllHs(crystal)
    if (not moving.GetNumAtoms() or moving.GetNumAtoms() != fixed.GetNumAtoms()
            or moving.GetNumAtoms() != pose.GetNumHeavyAtoms()
            or fixed.GetNumAtoms() != crystal.GetNumHeavyAtoms()):
        raise ValueError("unequal heavy atom counts")
    if moving.GetNumBonds() != fixed.GetNumBonds() or not fixed.HasSubstructMatch(moving):
        raise ValueError("unequal heavy atom graphs")
    value = rdMolAlign.CalcRMS(moving, fixed, maxMatches=1000000, symmetrizeConjugatedTerminalGroups=True)
    if not math.isfinite(value):
        raise ValueError("nonfinite RMSD")
    return value


def reference(z, system):
    path = system["crystal"]
    prepared_path = path.rsplit("/", 1)[0] + "/ligand_prepared.sdf"
    (ref,) = structures(z, path).values()
    (prepared,) = structures(z, prepared_path).values()
    if smiles(prepared) != smiles(ref):
        raise ValueError(f"prepared and crystal structures differ for {path}")
    return prepared, ref


def evaluate_system(work, system, prepared, crystal, *, seed):
    result = json.loads((work / "result.json").read_text(), object_pairs_hook=unique)
    verify_result(work, result)
    verify_protocol(work, result, system, seed)
    expected = graph(prepared)
    poses = {}
    for path in result["outputs"]:
        for mol in Chem.SDMolSupplier(str(work / path), removeHs=False):
            if mol is None or graph(mol) != expected:
                raise ValueError("invalid pose, changed atom order, charge or bond")
            if not np.isfinite(mol.GetConformer().GetPositions()).all():
                raise ValueError("nonfinite coordinates")
            index = int(mol.GetProp("ud2_pose_index"))
            if mol.GetProp("ud2_molecule_name") not in system["molecules"] or index in poses:
                raise ValueError("ligand mismatch or repeated rank")
            poses[index] = dict(rmsd=receptor_frame_rmsd(mol, crystal),
                                pose_score=float(mol.GetProp("vina_pose_score")),
                                affinity=float(mol.GetProp("vina_affinity_score")))
    if result["records"] != len(poses) or set(poses) != set(range(len(poses))) or not poses:
        raise ValueError("incomplete output")
    return [poses[i] for i in range(len(poses))]


def summarize(rows):
    valid = [row for row in rows if "poses" in row]
    result = dict(expected=len(rows), evaluated=len(valid), failures=len(rows) - len(valid))
    for top in (1, 5, 10):
        best = [min(p["rmsd"] for p in row["poses"][:top]) for row in valid]
        result[f"top{top}"] = dict(under_2A=sum(d < 2.0 for d in best),
                                   success=sum(d < 2.0 for d in best) / len(rows),
                                   median_valid=float(np.median(best)) if best else None)
    return result


def evaluate(args):
    job = json.loads((args.runs / "job.json").read_text())
    benchmark = json.loads(args.manifest.read_text())
    if benchmark["archive"] != SHA or benchmark["errors"]:
        raise ValueError("wrong or incomplete corpus")
    groups = args.groups or job["groups"]
    seeds = args.seeds or job["seeds"]
    if not set(groups) <= set(job["groups"]) & set(DOCK) or not set(seeds) <= set(job["seeds"]):
        raise ValueError("panel or seed outside the redocking job")
    details = defaultdict(dict)
    systems = benchmark["systems"]
    with archive(args.archive) as z:
        for key, system in systems.items():
            group = key.partition("/")[0]
            if group not in groups:
                continue
            prepared, crystal = reference(z, system)
            initial = receptor_frame_rmsd(prepared, crystal)
            for seed in seeds:
                work = args.runs / str(seed) / key
                row = dict(seed=seed, initial_rmsd=initial)
                try:
                    row["poses"] = evaluate_system(work, system, prepared, crystal, seed=seed)
                except (FileNotFoundError, ValueError, RuntimeError, KeyError) as exc:
                    row["error"] = str(exc)
                details[group][f"{key}/{seed}"] = row
    if set(details) != set(groups):
        raise ValueError("no results for requested group")
    summary = {g: summarize(records.values()) for g, records in details.items()}
    save(dict(binary=job["binary"], manifest=digest(args.manifest), archive=SHA, seeds=seeds,
              rmsd=rmsd_metric(), summary=summary, details=details), args.output)
    print(json.dumps(summary, indent=2))
    if any(s["failures"] for s in summary.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--groups", nargs="+", choices=DOCK)
    parser.add_argument("--seeds", nargs="+", type=int)
    evaluate(parser.parse_args())
