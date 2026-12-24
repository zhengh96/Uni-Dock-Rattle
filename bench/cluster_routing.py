"""Metamorphic test for per-ligand atom lists after stable partition by ligand size."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess

from rdkit import Chem
import yaml

from bench.grouped import read_ligands
from bench.paired_timing import package
from bench.run import collect, config, digest, save


def run(binary, work, cfg, names):
    work.mkdir(parents=True, exist_ok=False)
    (work / "input.yaml").write_text(yaml.safe_dump(cfg))
    with (work / "console.log").open("wb") as log:
        subprocess.run([binary, "input.yaml"], cwd=work, stdout=log, stderr=log, check=True,
                       env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                                PYTHONDONTWRITEBYTECODE="1"), timeout=600)
    return read_records(work, names)


def read_records(work, names):
    results = collect(work)
    texts = {}
    for path in results["outputs"]:
        reader = Chem.SDMolSupplier(str(work / path), removeHs=False, sanitize=False)
        for i, mol in enumerate(reader):
            name = mol.GetProp("_Name")
            # SDWriter puts the file-wide ordinal in every property header.
            structure, _ = reader.GetItemText(i).split("M  END\n", 1)
            properties = tuple(sorted((k, mol.GetProp(k)) for k in mol.GetPropNames()))
            texts.setdefault(name, []).append((structure, properties))
    if set(texts) != names:
        raise ValueError("incomplete output")
    return results, texts


def experiment(inputs, original, release, dest):
    path = inputs / "ligand.dms"
    small, medium = read_ligands(path)
    unchanged = {name for name, _ in small}
    changed = {name for name, _ in medium}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        names = [s for s, in db.execute("SELECT mol_name FROM ud2_molecules ORDER BY atom_offset")]
    if len(names) != len(unchanged | changed) or unchanged & changed:
        raise ValueError("nonunique names")
    # Both indices are valid even if an implementation routes a list to the wrong ligand.
    last = min(len(xyz) for _, xyz in small + medium) - 1
    if last < 1:
        raise ValueError("no alternative atom")
    cfg = config(inputs, 1234567)
    cfg["Settings"].update(search_mode="free")
    cfg["Advanced"].update(exhaustiveness=6, mc_steps=0, opt_steps=0, refine_steps=0,
                           num_pose=6, rescore_pool=6, rmsd_limit=10., energy_range=1.e8)
    result = dict(candidate=package(release), baseline=digest(original),
                  inputs={k: digest(inputs / k) for k in ("ligand.dms", "receptor.dms", "grid.json")},
                  unchanged_group=len(small), changed_group=len(medium), atoms=[0,last], trials={})
    for key, binary in (("original", original), ("candidate", release/"bin/ud2")):
        trials = result["trials"][key] = {}
        for mode in ("before", "after", "repeat"):
            cfg["Advanced"]["cluster_atom_indices"] = [
                [last if mode == "after" and n in changed else 0] for n in names]
            trials[mode], rows = run(binary, dest / key / mode, cfg, set(names))
            print(key, mode, trials[mode]["records"], flush=True)
            if mode == "before":
                control = rows
            elif mode == "after":
                effects = {k for k in names if rows[k] != control[k]}
                trials["cross_ligand"] = sorted(effects & unchanged)
                trials["own_list"] = len(effects & changed)
                trials["cross_count_changes"] = {
                    k: [len(control[k]), len(rows[k])] for k in sorted(effects & unchanged)
                    if len(rows[k]) != len(control[k])}
            elif rows != control or trials["repeat"] != trials["before"]:
                raise ValueError(f"{key} is not repeatable")
    save(result, dest / "routing.json")
    candidate = result["trials"]["candidate"]
    if candidate["cross_ligand"] or not candidate["own_list"]:
        raise ValueError("the candidate coupled ligands or ignored the cluster list")
    for key, row in result["trials"].items():
        print(key, len(row["cross_ligand"]), row["own_list"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("inputs", "original", "release", "dest"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    experiment(args.inputs.resolve(), args.original.resolve(), args.release.resolve(), args.dest.resolve())
