"""Invoke the pinned processing dispatcher against the staged CLI and Python package."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from rdkit import Chem
import yaml


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_report(work, case, samples):
    (path,) = (work / "out").glob("*.sdf")
    mols = list(Chem.SDMolSupplier(str(path), removeHs=False, sanitize=False))
    if not mols or any(m is None for m in mols):
        raise ValueError("invalid SDF")
    for i, m in enumerate(mols):
        if int(m.GetProp("ud2_pose_index")) != i:
            raise ValueError("incorrect ranking")
        for tag in ("vina_affinity_score", "vina_pose_score", "atom_inter_energy", "residue_labels",
                    "ff_total_energy"):
            if not m.HasProp(tag):
                raise ValueError(f"missing {tag}")
        if case == "cartesian" and not m.HasProp("ff_minimize_status"):
            raise ValueError("missing Cartesian diagnostics")
        if case == "selected":
            if len(mols) != len(samples):
                raise ValueError("incomplete external poses")
            observed = m.GetConformer().GetPositions()
            if len(observed) != len(samples[i]) or abs(observed-samples[i]).max() > 0.000051:
                raise ValueError("externally ranked poses changed")
    return dict(records=len(mols), sha256=digest(path))


def exercise_template(exe, ligand, receptor, work):
    work.mkdir()
    subprocess.run([exe, "--dump_config"], cwd=work, check=True, timeout=30)
    path = work / "default.yaml"
    cfg = yaml.safe_load(path.read_text())
    cfg["Inputs"].update(ligand_dms_full=str(ligand), receptor_dms_full=str(receptor))
    cfg["Settings"].update(task="score", decomp=True, center_x=-4.557, center_y=25.138,
                           center_z=-30.585, size_x=22, size_y=22, size_z=22)
    cfg["Hardware"]["ncpu"] = 1
    cfg["Outputs"]["dir"] = "out"
    path.write_text(yaml.safe_dump(cfg))
    subprocess.run([exe, "--log", "score.log", path], cwd=work, check=True, timeout=60)
    if not (work / "score.log").stat().st_size or (work / "ud.log").exists():
        raise ValueError("generated config ignored the requested log path")
    return check_report(work, "score", None)


def run(package, upstream, dest):
    package = package.resolve(strict=True)
    processing = upstream.resolve(strict=True) / "unidock/unidock_processing"
    fixture = processing.parent / "unidock_engine/test/data/ff_minimize/tyk2"
    meta = json.loads((package / "manifest.json").read_text())
    for name, expected in meta["sha256"].items():
        if digest(package / name) != expected:
            raise ValueError(f"staged file changed: {name}")
    sys.path[:0] = [str(package), str(processing)]
    os.environ["PATH"] = str(package / "bin") + os.pathsep + os.environ["PATH"]
    from core import engine
    import pipeline as standalone
    from unidock_engine.api.python import pipeline
    from ud2.dms import load
    from ud2.runner import ENGINE

    exe = package / "bin/ud2"
    if (Path(engine.__file__).resolve() != processing / "core/engine.py"
            or Path(standalone.__file__).resolve() != package / "pipeline.py"
            or standalone.run_docking_pipeline is not pipeline.run_docking_pipeline
            or not Path(pipeline.__file__).is_relative_to(package)
            or ENGINE != package / "libexec/dock" or engine.find_ud2_binary() != str(exe)):
        raise ValueError("unexpected engine resolution")
    if engine.ud2_version(str(exe)) != (0,4,8) or engine.pipeline_version(pipeline) != (0,4,8):
        raise ValueError("incompatible version")
    dest = dest.resolve()
    dest.mkdir(exist_ok=False, parents=True)
    ligand = fixture / "ligand_ejm42_enriched.dms"
    receptor = fixture / "receptor_enriched.dms"
    (mol,) = load(ligand, strict=False)
    ranked = dest / "selected.sqlite"
    samples = [[(a.xyz[0]+shift, *a.xyz[1:]) for a in mol.atoms] for shift in (1.75, 0.0, 1.75)]
    with closing(sqlite3.connect(ranked)) as db:
        db.execute("CREATE TABLE selected_poses(name TEXT, rank INTEGER, xyz TEXT)")
        for i in (1, 2, 0):
            xyz = " ".join(str(v) for p in samples[i] for v in p)
            db.execute("INSERT INTO selected_poses VALUES(?,?,?)", (mol.name, i, xyz))
        db.commit()
    results = {}
    for case in ("score", "selected", "screen", "cartesian"):
        inputs = dict(ligand_dms_full=str(ligand), receptor_dms_full=str(receptor))
        extra = {}
        if case == "selected":
            inputs["selected_poses"] = str(ranked)
        if case == "cartesian":
            extra["Advanced"] = dict(ff_minimize_mode=1)
        if case == "screen":
            extra["bias"] = dict(type="no", k=0.3)
        for route, launch in (("cli", engine.run_engine), ("python", engine.run_engine_pybind11)):
            work = dest / case / route
            work.mkdir(parents=True)
            cfg = engine.EngineConfig(seed=12345, exhaustiveness=4, randomize=True,
                mc_steps=8, opt_steps=5, refine_steps=8, rmsd_limit=1.0,
                num_pose=3, rescore_pool=5, energy_range=10.0, use_tor_lib=True,
                ff_minimize_steps=8 if case == "cartesian" else 0, ligand_dms=str(ligand),
                protein_dms=str(receptor), cluster_atom_indices_list=None, ncpu=1,
                task="screen" if case == "screen" else "score", search_mode="free",
                constraint_docking=False, decomp=True, center=(-4.557,25.138,-30.585),
                box_size=(22,22,22), output_dir=str(work / "out"), inputs=inputs,
                working_dir=str(work))
            launch(cfg, extra)
            row = check_report(work, case, samples)
            if results.setdefault(case, row) != row:
                raise ValueError(f"dispatcher routes disagree on {case}")
        print(case, row, flush=True)
    template = exercise_template(exe, ligand, receptor, dest / "template")
    if template != results["score"]:
        raise ValueError("template and dispatcher disagree on the same fixed pose")
    report = dict(build=meta["build"], manifest=digest(package / "manifest.json"), template=template,
                  dispatcher=digest(Path(engine.__file__)), routes=["cli","python"], cases=results)
    (dest / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("package", "upstream", "dest"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    run(args.package, args.upstream, args.dest)
