"""Report repeatability across all fixed seeds without collapsing pose ranks."""
import argparse
import json
import math
from pathlib import Path

from bench.corpus import SHA, check_roster, unique
from bench.paired import success
from bench.run import digest, save


def distribution(rows, seeds):
    if not seeds or any(type(seed) is not int for seed in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError("invalid seed set")
    systems = {}
    for key, row in rows.items():
        name, _, suffix = key.rpartition("/")
        seed = row["seed"]
        if not name or type(seed) is not int or seed not in seeds or suffix != str(seed):
            raise ValueError(f"invalid seed key {key}")
        initial = row["initial_rmsd"]
        if type(initial) not in (float, int) or not math.isfinite(initial) or initial < 0:
            raise ValueError(f"invalid initial RMSD for {key}")
        if initial != systems.setdefault(name, initial):
            raise ValueError(f"initial position differs for {key}")
    if not systems or len(rows) != len(systems)*len(seeds):
        raise ValueError("incomplete seed set")
    table = [[rows[f"{name}/{s}"] for s in seeds] for name in systems]
    result = dict(errors=[sum("error" in r for r in column) for column in zip(*table, strict=True)])
    for top in (1, 5, 10):
        trials = [[success(row, top) for row in runs] for runs in table]
        counts = [0] * (len(seeds)+1)
        for row in trials:
            counts[sum(row)] += 1
        hits = list(map(sum, zip(*trials, strict=True)))
        result[f"top{top}"] = dict(hits=hits, systems=counts)
    return result


def summarize(path):
    report = json.loads(path.read_text(), object_pairs_hook=unique)
    if report["archive"] != SHA or not report["details"]:
        raise ValueError("invalid archive or empty study")
    groups = {}
    for group, rows in report["details"].items():
        check_roster(group, {key.rpartition("/")[0] for key in rows})
        groups[group] = distribution(rows, report["seeds"])
    return dict(source=digest(path), seeds=report["seeds"], groups=groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    save(summarize(args.report), args.output)
