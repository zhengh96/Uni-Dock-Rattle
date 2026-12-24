"""Check output routing on the blinded, mixed-size D4 DMS without reading assay labels."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess

from rdkit import Chem
import numpy as np
import yaml

from bench.paired_timing import package
from bench.run import collect, config, digest, save


def read_ligands(path):
    groups = [[] for _ in range(5)]
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        rows = db.execute("""
            SELECT m.mol_name, m.atom_offset, m.natom, count(t.torsion_id)
            FROM ud2_molecules m LEFT JOIN ud2_torsions t USING(molecule_id)
            GROUP BY m.molecule_id ORDER BY m.atom_offset
        """)
        for name, offset, n, nt in rows:
            xyz = db.execute("SELECT x,y,z FROM particle WHERE id>=? AND id<? ORDER BY id",
                             (offset, offset+n)).fetchall()
            if len(xyz) != n or not name:
                raise ValueError("missing particle or title")
            k = next((i for i, (a,t) in enumerate(((40,8),(80,16),(120,24),(160,32)))
                      if n <= a and nt <= t), 4)
            groups[k].append((name, np.array(xyz)))
    used = [group for group in groups if group]
    if len(used) < 2 or max(map(len, used)) <= 64:
        raise ValueError("need multiple size classes and multiple process chunks")
    return used


def selection(path, groups):
    expected = []
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE selected_poses(name TEXT, rank INTEGER, xyz TEXT, PRIMARY KEY(name,rank))")
        for group in groups:
            items = []
            for name, xyz in (group[0], group[len(group)//2], group[-1]):
                for rank, shift in enumerate((0.125, -0.25)):
                    translated = xyz + np.array([shift, -shift, 0.])
                    db.execute("INSERT INTO selected_poses VALUES(?,?,?)",
                               (name, rank, " ".join(map(str, translated.ravel()))))
                    items.append((name, rank, translated))
            expected.append(items)
        db.commit()
    return expected


def validate(work, expected):
    result = collect(work)
    names = {f"out/ligand_{i}.sdf" for i in range(1, len(expected)+1)}
    if set(result["outputs"]) != names:
        raise ValueError(f"unexpected output files in {work}")
    error = 0.
    for i, group in enumerate(expected, 1):
        reader = Chem.SDMolSupplier(str(work / f"out/ligand_{i}.sdf"), removeHs=False, sanitize=False)
        for mol, (name, rank, xyz) in zip(reader, group, strict=True):
            if mol.GetProp("_Name") != name or int(mol.GetProp("ud2_pose_index")) != rank:
                raise ValueError(f"wrong molecule or pose for {name} at rank {rank}")
            if xyz is not None:
                got = mol.GetConformer().GetPositions()
                if xyz.shape != got.shape or not np.isfinite(got).all():
                    raise ValueError(f"invalid coordinates for {name}")
                error = max(error, float(np.abs(got - xyz).max()))
                if error > 0.0001:
                    raise ValueError(f"wrong coordinate for {name}, max error {error}")
    result.update(group_records=list(map(len, expected)), max_fixed_coordinate_error=error)
    return result


def experiment(root, baseline, release, dest, cpus):
    inputs = {key: digest(root / key) for key in ("ligand.dms", "receptor.dms", "grid.json")}
    groups = read_ligands(root / "ligand.dms")
    dest.mkdir(parents=True, exist_ok=False)
    result = dict(package=package(release), reference=digest(baseline), inputs=inputs, trials={})
    for task in ("score", "selected", "randomize"):
        cfg = config(root, 1234567)
        cfg["Settings"].update(task="score" if task == "selected" else task, search_mode="free")
        cfg["Advanced"].update(exhaustiveness=3, num_pose=3, rescore_pool=3, mc_steps=0)
        if task == "selected":
            db = dest / "poses.sqlite"
            expected = selection(db, groups)
            cfg["Inputs"]["selected_poses"] = str(db)
        elif task == "randomize":
            expected = [[(n, r, None) for n, _ in group for r in range(3)] for group in groups]
        else:
            expected = [[(n, 0, xyz) for n, xyz in group] for group in groups]
        trials = result["trials"][task] = {}
        for tag, binary, threads in (("original", baseline, 1), ("serial", release/"bin/ud2", 1),
                                     ("parallel", release/"bin/ud2", cpus)):
            work = dest / task / tag
            work.mkdir(parents=True)
            cfg["Hardware"]["ncpu"] = threads
            (work / "input.yaml").write_text(yaml.safe_dump(cfg))
            with (work / "console.log").open("wb") as log:
                subprocess.run([binary, "input.yaml"], cwd=work, stdout=log, stderr=log,
                               env=dict(os.environ, OMP_NUM_THREADS=str(threads), OPENBLAS_NUM_THREADS="1",
                                        PYTHONDONTWRITEBYTECODE="1"), check=True, timeout=300)
            trials[tag] = dict(threads=threads, **validate(work, expected))
            print(task, tag, trials[tag]["group_records"], flush=True)
        if trials["serial"]["outputs"] != trials["parallel"]["outputs"]:
            raise ValueError("candidate SDFs changed with the thread budget")
    if inputs != {key: digest(root / key) for key in inputs} or package(release) != result["package"]:
        raise ValueError("inputs or candidate changed during the experiment")
    save(result, dest / "grouped.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("inputs", "baseline", "release", "dest"):
        p.add_argument(key, type=Path)
    p.add_argument("--cpus", type=int, default=3)
    args = p.parse_args()
    if not 2 <= args.cpus <= len(os.sched_getaffinity(0)):
        p.error("need two or more available logical CPUs")
    experiment(args.inputs.resolve(), args.baseline.resolve(), args.release.resolve(), args.dest.resolve(), args.cpus)
