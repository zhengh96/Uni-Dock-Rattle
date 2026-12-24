"""Alternate two search implementations, retaining all ranks and tracking divergence."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import statistics
import subprocess
import time

import numpy as np
import yaml

from bench.corpus import archive
from bench.profile_grid import cpu, request
from bench.redock import reference, receptor_frame_rmsd
from bench.run import digest, save
from ud2.config import resolve
from ud2.dms import load
from ud2.output import records


def score(response, cfg, mol, crystal):
    poses = records(io.StringIO(response.decode()), cfg, [mol], None)
    return [dict(rmsd=receptor_frame_rmsd(p, crystal), score=float(p.GetProp("vina_pose_score")))
            for p in poses]


def profile(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    engines = {"before": args.before.resolve(strict=True), "after": args.after.resolve(strict=True)}
    summary = dict(binaries={k: digest(v) for k,v in engines.items()}, manifest=digest(args.manifest),
                   order=["before/after", "after/before"], cases={})
    specs = json.loads(args.manifest.read_text())["systems"]
    with archive(args.archive) as data:
        for path in args.configs:
            key = "/".join(path.parts[-3:-1])
            if key in summary["cases"] or not key.startswith("Astex/"):
                raise ValueError(f"invalid development case {key}")
            spec = specs[key]
            cfg = resolve(yaml.safe_load(path.read_text()))
            if (digest(cfg.ligand) != spec["ligand"] or digest(cfg.receptor) != spec["receptor"]
                    or cfg.decomp or cfg.task != "screen" or cfg.grid != spec["grid"]):
                raise ValueError(f"unexpected input for {key}")
            payload = request(path)
            (mol,) = load(cfg.ligand)
            _, crystal = reference(data, spec)
            results = {}
            for order in (["before", "after"], ["after", "before"]):
                for name in order:
                    begin = cpu()
                    start = time.perf_counter_ns()
                    run = subprocess.run([engines[name]], input=payload, capture_output=True,
                                         check=True, timeout=1200)
                    wall, spent = time.perf_counter_ns() - start, cpu() - begin
                    if run.stderr or not run.stdout:
                        raise ValueError("unexpected engine output")
                    output = hashlib.sha256(run.stdout).hexdigest()
                    if name not in results:
                        poses = score(run.stdout, cfg, mol, crystal)
                        if not poses or not all(np.isfinite(r["rmsd"]+r["score"]) for r in poses):
                            raise ValueError("invalid output")
                        results[name] = dict(poses=poses, cpu=[], wall_ns=[], output=output)
                    row = results[name]
                    if output != row["output"]:
                        raise ValueError(f"{key}/{name} not reproducible")
                    row["cpu"].append(spent)
                    row["wall_ns"].append(wall)
            ratio = statistics.median(results["before"]["cpu"]) / statistics.median(results["after"]["cpu"])
            summary["cases"][key] = dict(input=hashlib.sha256(payload).hexdigest(),
                                         results=results, cpu_ratio=ratio)
            save(summary, root / "profile.json")
            print(key, ratio, [results[k]["poses"][0] for k in engines], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("archive", "manifest", "before", "after", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("configs", nargs="+", type=Path)
    profile(parser.parse_args())
