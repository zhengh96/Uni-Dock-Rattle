"""Count wall times from original CPU diagnostics. A warning is not proof of truncation."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from bench.run import save


def audit(root, seeds=None):
    job = json.loads((root / "job.json").read_text())
    seeds = job["seeds"] if seeds is None else seeds
    if not seeds or len(set(seeds)) != len(seeds) or not set(seeds) <= set(job["seeds"]):
        raise ValueError("invalid or repeated seed")
    counts = Counter()
    by_system = {}
    for seed in seeds:
        for key in job["systems"]:
            work = root / str(seed) / key
            if not (work / "result.json").exists():
                counts["pending"] += 1
                continue
            counts["complete"] += 1
            durations = [int(t) for t in re.findall(r"Slow pose \d+: (\d+) ms", (work / "console.log").read_text())]
            if durations:
                counts["over_1s"] += len(durations)
                counts["reported_ge_2s"] += sum(t >= 2000 for t in durations)
                counts["systems_ge_2s"] += int(max(durations) >= 2000)
                by_system[f"{seed}/{key}"] = durations
    return dict(binary=job["binary"], seeds=seeds, counts=counts, warnings_ms=by_system)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runs", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--seeds", nargs="+", type=int)
    args = p.parse_args()
    report = audit(args.runs, args.seeds)
    save(report, args.output)
    print(report["counts"])
