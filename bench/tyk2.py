"""Exercise one executable per run on the enriched TYK2 fixture from unidock-agent."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import time

import numpy as np
from rdkit import Chem
import yaml


CASES = {
    "score": ("score", {}, {}),
    "distance": ("score", {"angular_hbond": False}, {}),
    "charged": ("score", {"rescore_weights": {"elec": 0.2, "elec_charged_scale": 0.5}}, {}),
    "optimize": ("optimize", {}, {}),
    "randomize": ("randomize", {}, {}),
    "mc": ("mc", {}, {}),
    "screen": ("screen", {}, {}),
    "constrained": ("screen", {"constraint_docking": True}, {}),
    "inner": ("screen", {"inner_box": 10.0}, {}),
    "internal": ("score", {}, {"ff_minimize_steps": 8}),
    "cartesian": ("score", {}, {"ff_minimize_steps": 8, "ff_minimize_mode": 1}),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_pose_sum(scores, precision="binary32"):
    # The two executable formats use different arithmetic before SDF rounding.
    scalar = {"binary32": np.float32, "binary64": np.float64}[precision]
    parts = [scores["vina_pose_" + key] for key in ("intra", "inter", "penalty")]
    decimal = 0.000500001
    ends = [sum((scalar(p + offset) for p in parts), scalar(0))
            for offset in (-decimal, decimal)]
    total = scores["vina_pose_score"]
    if not float(ends[0]) - decimal <= total <= float(ends[1]) + decimal:
        raise ValueError(f"pose components do not sum: {parts}, {total}")
    return math.fsum(parts) - total


def read_output(path, xyz, elements, fixed, precision):
    molecules = list(Chem.SDMolSupplier(str(path), removeHs=False, sanitize=False))
    if not molecules or any(m is None for m in molecules):
        raise ValueError(f"missing or invalid SDF records in {path}")
    result = []
    for mol in molecules:
        if [a.GetAtomicNum() for a in mol.GetAtoms()] != elements:
            raise ValueError("atom order or elements changed")
        coords = mol.GetConformer().GetPositions()
        if not np.isfinite(coords).all():
            raise ValueError("nonfinite coordinates")
        heavy = np.array(elements) > 1
        delta = coords[heavy] - xyz[heavy]
        rmsd = float(np.sqrt(np.mean(np.sum(delta ** 2, axis=1))))
        if fixed and np.max(np.abs(coords - xyz)) > 0.0001:
            raise ValueError("fixed-pose scoring moved atoms")
        scores = {name: float(mol.GetProp(name)) for name in (
            "vina_pose_score", "vina_affinity_score", "vina_pose_inter",
            "vina_pose_intra", "vina_pose_penalty", "vina_binding_free_energy",
        )}
        if not all(map(math.isfinite, scores.values())):
            raise ValueError("nonfinite score")
        if scores["vina_affinity_score"] != scores["vina_binding_free_energy"]:
            raise ValueError("inconsistent affinity alias")
        scores["pose_sum_residual"] = check_pose_sum(scores, precision)
        for key in ("atom_inter_energy", "residue_inter_energy"):
            values = [float(x) for x in mol.GetProp(key).split()]
            if not values or not all(map(math.isfinite, values)):
                raise ValueError(f"invalid {key}")
            if key.startswith("atom") and len(values) != len(elements):
                raise ValueError("decomposition length mismatch")
            err = abs(math.fsum(values) - scores["vina_pose_inter"])
            if err > 0.000501 + 0.00005 * len(values):
                raise ValueError(f"{key} inconsistent with inter energy, error {err}")
        for key in ("ff_total_energy", "ff_interaction_energy", "ff_intra_ligand_energy",
                    "opt_ff_vina_affinity_score", "ff_minimize_gradient_norm"):
            if mol.HasProp(key):
                scores[key] = float(mol.GetProp(key))
                if not math.isfinite(scores[key]):
                    raise ValueError(f"nonfinite {key}")
        if mol.HasProp("ff_minimize_status"):
            scores["ff_minimize_status"] = mol.GetProp("ff_minimize_status")
            scores["ff_minimize_steps"] = int(mol.GetProp("ff_minimize_steps"))
        result.append(dict(scores, input_heavy_rmsd=rmsd, tags=sorted(mol.GetPropNames())))
    return result


def verify_regression(summary, reference):
    """Compare the fixed TYK2 calculations at the precision published in SDF."""
    if any(summary[key] != reference[key] for key in ("inputs", "seed", "threads")):
        raise ValueError("different TYK2 inputs or sampling controls")
    cases = summary["cases"]
    if set(cases) != set(CASES) or any(c["returncode"] or "error" in c or not c["poses"]
                                      for c in cases.values()):
        raise ValueError("incomplete or failed TYK2 modes")
    for case in ("score", "distance", "charged"):
        actual, = cases[case]["poses"]
        expected, = reference["cases"][case]["poses"]
        for field in ("vina_pose_score", "vina_affinity_score", "vina_pose_inter", "vina_pose_intra",
                      "vina_pose_penalty", "ff_total_energy", "ff_intra_ligand_energy", "ff_interaction_energy"):
            if actual[field] != expected[field]:
                raise ValueError(f"{case} {field} changed from {expected[field]} to {actual[field]}")
    initial = cases["score"]["poses"][0]["ff_total_energy"]
    for case in ("internal", "cartesian"):
        final = cases[case]["poses"][0]["ff_total_energy"]
        if not math.isfinite(final) or final >= initial:
            raise ValueError(f"{case} failed to lower TYK2 energy")


def run(args):
    exe = args.binary.resolve(strict=True)
    data = args.data.resolve(strict=True)
    ligand = data / "ligand_ejm42_enriched.dms"
    receptor = data / "receptor_enriched.dms"
    with sqlite3.connect(ligand.as_uri() + "?mode=ro", uri=True) as con:
        atoms = con.execute("select anum,x,y,z from particle order by id").fetchall()
    xyz = np.array([r[1:] for r in atoms])
    elements = [r[0] for r in atoms]
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    summary = {
        "binary": digest(exe), "inputs": {p.name: digest(p) for p in (ligand, receptor)},
        "platform": platform.platform(), "seed": args.seed, "threads": 1, "cases": {},
        "precision": args.precision,
    }
    for name, (task, settings, advanced) in CASES.items():
        work = root / name
        work.mkdir()
        cfg = {
            "Inputs": {"ligand_dms_full": str(ligand), "receptor_dms_full": str(receptor)},
            "Outputs": {"dir": "out"}, "Hardware": {"ncpu": 1},
            "Settings": dict(task=task, search_mode="free", decomp=True,
                             center_x=-4.557, center_y=25.138, center_z=-30.585,
                             size_x=22, size_y=22, size_z=22, **settings),
            "Advanced": dict(seed=args.seed, exhaustiveness=4, mc_steps=8, opt_steps=5,
                             refine_steps=8, num_pose=3, rescore_pool=5, energy_range=10,
                             rmsd_limit=1, tor_lib=True, **advanced),
        }
        (work / "input.yaml").write_text(yaml.safe_dump(cfg))
        row = summary["cases"][name] = {}
        start = time.monotonic_ns()
        try:
            with (work / "console.log").open("wb") as log:
                proc = subprocess.run([exe, "input.yaml"], cwd=work, stdout=log, stderr=log,
                                      env=dict(os.environ, OMP_NUM_THREADS="1"), timeout=120)
            row["wall_ns"] = time.monotonic_ns() - start
            row["returncode"] = proc.returncode
            proc.check_returncode()
            path, = (work / "out").glob("*.sdf")
            row["sdf"] = path.name
            row["sha256"] = digest(path)
            fixed = task == "score" and advanced.get("ff_minimize_steps", 0) == 0
            row["poses"] = read_output(path, xyz, elements, fixed, args.precision)
            if task in ("score", "optimize") and len(row["poses"]) != 1:
                raise ValueError("expected one pose")
            if task == "randomize" and len(row["poses"]) != cfg["Advanced"]["exhaustiveness"]:
                raise ValueError("incomplete randomization")
            if name in ("internal", "cartesian"):
                first = row["poses"][0]
                if "ff_total_energy" not in first or "opt_ff_vina_affinity_score" not in first:
                    raise ValueError("missing FF results")
                if name == "cartesian":
                    if first["ff_minimize_status"] == "nonfinite energy or gradient":
                        raise ValueError("FF failed with nonfinite values")
                    if not 0 <= first["ff_minimize_steps"] <= advanced["ff_minimize_steps"]:
                        raise ValueError("invalid FF iteration count")
        except (subprocess.SubprocessError, ValueError, KeyError, OSError) as error:
            row["error"] = str(error)
        print(name, row.get("error", "ok"), flush=True)
        (root / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    if args.regression:
        verify_regression(summary, json.loads(args.regression.read_text()))
    return int(any("error" in row for row in summary["cases"].values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("data", type=Path, help="unidock_engine/test/data/ff_minimize/tyk2")
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--precision", choices=("binary32", "binary64"), default="binary32")
    parser.add_argument("--regression", type=Path)
    raise SystemExit(run(parser.parse_args()))
