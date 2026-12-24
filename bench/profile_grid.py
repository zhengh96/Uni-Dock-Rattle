"""Compare two numeric builds on identical requests, including all emitted bytes."""

import argparse
import hashlib
import io
from pathlib import Path
import resource
import statistics
import subprocess
import time

import yaml

from bench.run import digest, save
from ud2 import forcefield
from ud2.config import resolve
from ud2.dms import load
from ud2.protocol import write_batch


def request(path):
    cfg = resolve(yaml.safe_load(path.read_text()))
    if cfg.selected or cfg.ncpu != 1:
        raise ValueError("expected a single-threaded search input without external poses")
    (rec,) = load(cfg.receptor, receptor=True, strict=False)
    ligands = load(cfg.ligand, use_ranges=cfg.use_ranges, strict=False)
    data = io.StringIO()
    local = (25 + max(m.size for m in ligands)) // 3 if cfg.local < 0 else cfg.local
    cfg.header(data, range(len(ligands)), ligands, local)
    write_batch(data, cfg.grid, rec, ligands, cfg.angular)
    forcefield.write(data, forcefield.prepare(cfg, ligands, rec), cfg, ligands)
    return data.getvalue().encode()


def cpu():
    t = resource.getrusage(resource.RUSAGE_CHILDREN)
    return t.ru_utime + t.ru_stime


def trial(exe, data):
    t = cpu()
    start = time.perf_counter_ns()
    result = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=900)
    wall = time.perf_counter_ns() - start
    elapsed = cpu() - t
    if not result.stdout or result.stderr:
        raise ValueError(f"unexpected process output {result.stderr[-1000:]!r}")
    return dict(cpu_seconds=elapsed, wall_ns=wall,
                output=hashlib.sha256(result.stdout).hexdigest())


def profile(before, after, configs, repeats):
    if repeats < 2:
        raise ValueError("need both trial orders")
    result = dict(before=digest(before), after=digest(after), trials=[])
    for cfg in configs:
        data = request(cfg)
        pairs = []
        for i in range(repeats):
            order = [before, after] if i % 2 == 0 else [after, before]
            row = [trial(exe, data) for exe in order]
            if i % 2:
                row.reverse()
            pairs.append(row)
        if len({r["output"] for row in pairs for r in row}) != 1:
            raise ValueError(f"output differs on {cfg}")
        medians = [statistics.median(p[j]["cpu_seconds"] for p in pairs) for j in range(2)]
        result["trials"].append(dict(system=cfg.parent.name, input=hashlib.sha256(data).hexdigest(),
                                     pairs=pairs, cpu_median=medians, speedup=medians[0]/medians[1]))
        print(cfg.parent.name, medians, medians[0]/medians[1], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("before", "after", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("configs", type=Path, nargs="+")
    parser.add_argument("--repeats", type=int, default=4)
    args = parser.parse_args()
    save(profile(args.before, args.after, args.configs, args.repeats), args.out)
