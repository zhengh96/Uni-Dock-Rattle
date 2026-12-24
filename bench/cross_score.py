"""Rescore the union of emitted poses with each engine in independent processes."""

import argparse
from collections import Counter
from contextlib import closing
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess

import numpy as np
import yaml
from rdkit import Chem

from bench.corpus import SHA, archive
from bench.redock import evaluate_system, reference
from bench.run import collect, digest, save, verify_result


def read(work, result):
    records = {}
    for path in result["outputs"]:
        for mol in Chem.SDMolSupplier(str(work / path), removeHs=False):
            rank = int(mol.GetProp("ud2_pose_index"))
            xyz = mol.GetConformer().GetPositions()
            score = float(mol.GetProp("vina_pose_score"))
            penalty = float(mol.GetProp("vina_box_penalty"))
            if rank in records or not np.isfinite(xyz).all() or not math.isfinite(score + penalty):
                raise ValueError("invalid record")
            records[rank] = (xyz, score, penalty)
    return [records[i] for i in range(len(records))]


def fixed(exe, path, request, table, positions):
    path.mkdir()
    n = len(positions)
    cfg = dict(Inputs=dict(request["Inputs"], selected_poses=str(table)),
               Outputs=dict(dir="out"), Hardware=dict(ncpu=1),
               Settings=dict(request["Settings"], task="score", search_mode="free"),
               Advanced=dict(seed=request["Advanced"]["seed"], num_pose=n, rescore_pool=n, tor_lib=True))
    (path / "input.yaml").write_text(yaml.safe_dump(cfg))
    with (path / "console.log").open("wb") as log:
        subprocess.run([exe, "input.yaml"], cwd=path, stdout=log, stderr=log, check=True,
                       timeout=300, env=dict(os.environ, OMP_NUM_THREADS="1"))
    output = read(path, collect(path))
    if len(output) != n or any(np.max(abs(x-y)) > 0.000051
                               for (x, _, _), y in zip(output, positions, strict=True)):
        raise ValueError(f"poses reordered or changed at {path}")
    return [(score, penalty) for _, score, penalty in output]


def compare(z, key, spec, seed, jobs, dest):
    prepared, crystal = reference(z, spec)
    (name,) = spec["molecules"]
    coords = []
    rows = []
    request = None
    for source, (runs, _) in jobs.items():
        work = runs / str(seed) / key
        details = evaluate_system(work, spec, prepared, crystal, seed=seed)
        result = json.loads((work / "result.json").read_text())
        verify_result(work, result)
        if request is None:
            request = result["request"]
        if request != result["request"] or request["config"]["Advanced"]["seed"] != seed:
            raise ValueError(f"unmatched requests for {key}")
        for i, ((xyz, score, penalty), record) in enumerate(zip(read(work, result), details, strict=True)):
            rows.append(dict(source=source, rank=i, pose_score=score, input_penalty=penalty, rmsd=record["rmsd"]))
            coords.append(xyz)
    dest.mkdir(parents=True)
    table = dest / "selected.sqlite"
    with closing(sqlite3.connect(table)) as db:
        db.execute("CREATE TABLE selected_poses(name TEXT, rank INTEGER, xyz TEXT)")
        for i, points in enumerate(coords):
            db.execute("INSERT INTO selected_poses VALUES(?,?,?)",
                       (name, i, " ".join(map(str, points.ravel()))))
        db.commit()
    for engine, (_, binary) in jobs.items():
        scores = fixed(binary, dest / engine, request["config"], table, coords)
        for row, (score, penalty) in zip(rows, scores, strict=True):
            row[engine] = score
            row[engine+"_penalty"] = penalty
    return rows


def summarize(rows):
    result = {"max_difference": max(abs(r["reference"]-r["candidate"]) for r in rows)}
    result["max_difference_without_wall"] = max(
        abs((r["reference"]-r["reference_penalty"]) - (r["candidate"]-r["candidate_penalty"]))
        for r in rows)
    for source in ("reference", "candidate"):
        group = [r for r in rows if r["source"] == source]
        result[source] = dict(first_hit=group[0]["rmsd"] < 2,
                              best_rmsd=min(r["rmsd"] for r in group),
                              first_success_rank=next((r["rank"] for r in group if r["rmsd"] < 2), None))
    winners = {}
    for engine in ("reference", "candidate"):
        best = min(r[engine] for r in rows)
        tied = [r for r in rows if r[engine] == best]
        winners[engine] = dict(score=best, minimum_rmsd=min(r["rmsd"] for r in tied),
                               maximum_rmsd=max(r["rmsd"] for r in tied), tied=len(tied))
    return result | {"union": winners, "poses": rows}


def run(args):
    manifest = json.loads(args.manifest.read_text())
    if manifest["archive"] != SHA or manifest["errors"]:
        raise ValueError("wrong corpus")
    jobs = {k: (getattr(args, k+"_runs"), getattr(args, k).resolve(strict=True))
            for k in ("reference", "candidate")}
    for runs, exe in jobs.values():
        job = json.loads((runs / "job.json").read_text())
        if digest(exe) != job["binary"] or args.seed not in job["seeds"]:
            raise ValueError("wrong executable or seed")
    root = args.dest.resolve()
    root.mkdir(parents=True, exist_ok=False)
    cases = {}
    counts = Counter()
    with archive(args.archive) as z:
        for key, spec in manifest["systems"].items():
            if not key.startswith("Astex/"):
                continue
            row = summarize(compare(z, key, spec, args.seed, jobs, root / key))
            cases[key] = row
            for src, other in [("reference", "candidate"), ("candidate", "reference")]:
                if row[src]["first_hit"] and not row[other]["first_hit"]:
                    counts[other + "_lost"] += 1
                    if row[other]["best_rmsd"] >= 2:
                        counts[other + "_absent"] += 1
                    if row["union"][other]["maximum_rmsd"] < 2:
                        counts[other + "_union_hit"] += 1
            counts["poses"] += len(row["poses"])
            counts["systems"] += 1
            print(key, row["max_difference"], flush=True)
    save(dict(seed=args.seed, manifest=digest(args.manifest), counts=counts, cases=cases,
              launchers={src: digest(exe) for src, (_, exe) in jobs.items()}), root / "summary.json")
    print(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("archive","manifest","reference_runs","candidate_runs","reference","candidate","dest"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--seed", type=int, default=1234567)
    run(parser.parse_args())
