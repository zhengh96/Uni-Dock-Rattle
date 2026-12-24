"""Independent processes score the same crystal coordinates through the selected pose interface."""

import argparse
from contextlib import closing
import io
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess

import numpy as np
from rdkit import Chem
import yaml

from bench.corpus import archive, DOCK
from bench.redock import reference
from bench.run import digest, save
from ud2.dms import load, selected_poses
from ud2.protocol import write_batch


FIELDS = ("vina_pose_score", "vina_pose_intra", "vina_pose_inter", "vina_pose_penalty",
          "vina_intra", "vina_inter", "vina_affinity_score",
          "ud2_torsion_strain_raw", "ud2_polar_env_raw", "ud2_arom_contact_raw")


def crystal_xyz(z, spec):
    prepared, ref = reference(z, spec)
    indices = ref.GetSubstructMatch(prepared, useChirality=True)
    if not indices or len(indices) != ref.GetNumAtoms() or len(indices) != prepared.GetNumAtoms():
        raise ValueError("crystal does not match the full prepared graph")
    xyz = ref.GetConformer().GetPositions()[list(indices)]
    if not np.isfinite(xyz).all():
        raise ValueError("invalid crystal coordinates")
    return xyz


def test_case(args, work, inputs, spec, xyz):
    work.mkdir(parents=True, exist_ok=False)
    receptor = inputs / "receptor.dms"
    ligand = inputs / "ligand.dms"
    if digest(receptor) != spec["receptor"] or digest(ligand) != spec["ligand"]:
        raise ValueError("DMS digest mismatch")
    (name,) = spec["molecules"]
    db = work / "selected.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("CREATE TABLE selected_poses(name TEXT, rank INTEGER, xyz TEXT)")
        conn.execute("INSERT INTO selected_poses VALUES(?,0,?)", (name, " ".join(map(str, xyz.ravel()))))
        conn.commit()
    cfg = {
        "Inputs": dict(ligand_dms_full=str(ligand), receptor_dms_full=str(receptor), selected_poses=str(db)),
        "Outputs": {"dir": "out"}, "Hardware": {"ncpu": 1},
        "Settings": dict(task="score", search_mode="free", decomp=True,
                         angular_hbond=args.angular, **spec["grid"]),
        "Advanced": dict(seed=1234567, num_pose=1, rescore_pool=1, tor_lib=True),
    }
    (work / "input.yaml").write_text(yaml.safe_dump(cfg))
    # Only DMS and the selected pose are visible to the development scorer.
    (lig,) = load(ligand)
    (rec,) = load(receptor, receptor=True)
    (positions,) = selected_poses(db, lig, 1)
    stream = io.StringIO()
    write_batch(stream, spec["grid"], rec, [lig], angular=args.angular, selected={lig.key: [positions]})
    run = subprocess.run([args.scorer], input=stream.getvalue(), cwd=work, capture_output=True,
                         text=True, check=True, timeout=60)
    values = list(map(float, run.stdout.split()))
    if len(values) != 16 or not all(map(math.isfinite, values)):
        raise ValueError("malformed development scorer result")
    actual = dict(zip(FIELDS, values[4:-2], strict=True))
    if any(abs(x - actual["vina_pose_inter"]) > 1e-9 for x in values[-2:]):
        raise ValueError("ligand and receptor decompositions do not sum to inter energy")
    with (work / "reference.log").open("wb") as log:
        subprocess.run([args.reference, "input.yaml"], cwd=work, stdout=log, stderr=log,
                       env=dict(os.environ, OMP_NUM_THREADS="1"), check=True, timeout=60)
    (sdf,) = (work / "out").glob("*.sdf")
    (mol,) = Chem.SDMolSupplier(str(sdf), removeHs=False, sanitize=False)
    if mol is None or mol.GetProp("ud2_molecule_name") != name:
        raise ValueError("wrong reference molecule")
    if not np.allclose(mol.GetConformer().GetPositions(), xyz, rtol=0, atol=0.0001):
        raise ValueError("reference moved the externally supplied atoms")
    baseline = {key: float(mol.GetProp(key)) for key in FIELDS}
    if not all(map(math.isfinite, baseline.values())):
        raise ValueError("nonfinite reference score")
    return dict(baseline=baseline, observed=actual, topology=values[:4])


def compare(args):
    args.scorer = args.scorer.resolve(strict=True)
    args.reference = args.reference.resolve(strict=True)
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    root = args.corpus.resolve(strict=True)
    manifest = root / "evaluation.json"
    data = json.loads(manifest.read_text())
    if data["errors"]:
        raise ValueError("incomplete benchmark manifest")
    report = dict(reference=digest(args.reference), scorer=digest(args.scorer),
                  manifest=digest(manifest), build=args.build, angular=args.angular, cases={}, errors={})
    with archive(args.archive) as z:
        for key, spec in data["systems"].items():
            if key.partition("/")[0] not in args.groups:
                continue
            try:
                report["cases"][key] = test_case(args, args.output / key, root / "inputs" / key, spec,
                                                 crystal_xyz(z, spec))
            except (ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
                print(key, exc, flush=True)
                report["errors"][key] = str(exc)
    summary = report["summary"] = {}
    for field in FIELDS:
        delta = {k: abs(r["observed"][field] - r["baseline"][field]) for k, r in report["cases"].items()}
        if delta:
            summary[field] = dict(mean=math.fsum(delta.values()) / len(delta), maximum=max(delta.values()),
                                  worst=max(delta, key=delta.get), over_0_001=sum(d > 0.001 for d in delta.values()))
    save(report, args.output / "comparison.json")
    print(len(report["cases"]), "scored,", len(report["errors"]), "errors")
    for k, v in summary.items():
        print(k, v)
    if report["errors"] or not report["cases"]:
        raise SystemExit(1)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument("corpus", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("scorer", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--build", choices=["rustc-development", "rattle"], required=True)
    p.add_argument("--groups", nargs="+", choices=DOCK, default=DOCK)
    p.add_argument("--angular", action=argparse.BooleanOptionalAction, default=True)
    compare(p.parse_args())
