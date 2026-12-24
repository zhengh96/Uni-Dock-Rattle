"""Time and validate both CPU CLIs on the same inputs in alternating order."""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import resource
import statistics
import subprocess
import time

import yaml

from bench.corpus import SHA, archive
from bench.redock import evaluate_system, reference
from bench.run import collect, config, digest, package, save


def trial(exe, work, request, spec, prepared, crystal):
    work.mkdir(parents=True, exist_ok=False)
    (work / "input.yaml").write_text(yaml.safe_dump(request["config"]))
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", CUDA_VISIBLE_DEVICES="")
    pre = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter_ns()
    run = subprocess.run([exe, "input.yaml"], cwd=work, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, timeout=1800)
    wall = time.perf_counter_ns() - start
    post = resource.getrusage(resource.RUSAGE_CHILDREN)
    (work / "console.log").write_bytes(run.stdout)
    run.check_returncode()
    cpu = post.ru_utime + post.ru_stime - pre.ru_utime - pre.ru_stime
    result = dict(request=request, returncode=run.returncode, elapsed_ns=wall, **collect(work))
    save(result, work / "result.json")
    poses = evaluate_system(work, spec, prepared, crystal, seed=request["config"]["Advanced"]["seed"])
    slow = [int(t) for t in re.findall(rb"Slow pose \d+: (\d+) ms", run.stdout)]
    return dict(sha256=result["outputs"], wall=wall / 1e9, cpu=cpu, poses=poses,
                cpu_fraction=cpu * 1e9 / wall, slow_ms=slow)


def summarize(rows):
    names = ("reference", "candidate")
    for k in names:
        if any(row[k]["sha256"] != rows[0][k]["sha256"] for row in rows):
            raise ValueError(f"{k} repeats produced different output")
    speedup = {}
    for key in ("wall", "cpu"):
        left, right = (statistics.median(row[k][key] for row in rows) for k in names)
        speedup[key] = left / right
    return dict(speedup=speedup, min_cpu_fraction=min(row[k]["cpu_fraction"] for row in rows for k in names),
                max_warning_ms=max((ms for row in rows for ms in row["reference"]["slow_ms"]), default=0))


def compare(args):
    cores = sorted(os.sched_getaffinity(0))
    if len(cores) != 1 or args.repeats < 2 or args.repeats % 2:
        raise ValueError("pin to one CPU and choose an even repeat count of at least two")
    source = args.reference.resolve(strict=True)
    root = args.package.resolve(strict=True)
    executables = dict(reference=source, candidate=root / "bin/ud2")
    info = json.loads(args.manifest.read_text())
    if info["archive"] != SHA or info["errors"]:
        raise ValueError("incorrect benchmark")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = dict(platform=platform.platform(), core=cores[0], reference=digest(source),
                  candidate=package(root), repeats=args.repeats, seed=args.seed,
                  manifest=digest(args.manifest), evaluations={})
    with archive(args.archive) as z:
        for key in args.systems:
            if key in report["evaluations"] or not key.startswith("Astex/"):
                raise ValueError("expected distinct Astex development cases")
            system = info["systems"][key]
            inputs = (args.manifest.resolve().parent / "inputs" / key).resolve(strict=True)
            req = dict(config=config(inputs, args.seed),
                       inputs={f: digest(inputs / f) for f in ("ligand.dms", "receptor.dms", "grid.json")})
            prepared, crystal = reference(z, system)
            trials = []
            for i in range(args.repeats):
                order = ["reference", "candidate"]
                if i % 2:
                    order.reverse()
                row = dict(order=order)
                for name in order:
                    work = output / key / str(i) / name
                    row[name] = trial(executables[name], work, req, system, prepared, crystal)
                trials.append(row)
            case = dict(trials=trials, request=digest(output / key / "0/reference/input.yaml"))
            report["evaluations"][key] = case
            save(report, output / "report.json")
            case.update(summarize(trials))
            save(report, output / "report.json")
            print(key, case["speedup"], case["min_cpu_fraction"], case["max_warning_ms"], flush=True)
    if package(root) != report["candidate"] or digest(source) != report["reference"]:
        raise ValueError("binaries changed during the study")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("archive", "manifest", "reference", "package", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--seed", type=int, default=1234567)
    p.add_argument("--repeats", type=int, default=4)
    p.add_argument("systems", nargs="+")
    compare(p.parse_args())
