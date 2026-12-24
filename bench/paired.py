"""Paired molecular-system bootstrap, conditional on a fixed common seed set."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from bench.corpus import SHA, check_roster, unique
from bench.redock import rmsd_metric
from bench.run import save


def interval(differences, seeds):
    """Exact empirical resampling distribution up to floating arithmetic."""
    n = len(differences)
    if not n or not seeds or any(abs(d) > seeds for d in differences):
        raise ValueError("invalid counts")
    pmf = np.bincount(np.array(differences) + seeds, minlength=2*seeds+1) / n
    dist = np.ones(1)
    for _ in range(n):
        dist = np.convolve(dist, pmf)
    indices = np.searchsorted(np.cumsum(dist), [0.025, 0.05, 0.975])
    return ((indices - n*seeds)/(n*seeds)).tolist()


def success(row, top):
    if "error" in row:
        if "poses" in row:
            raise ValueError("ambiguous result")
        return False
    distances = [p["rmsd"] for p in row["poses"]]
    if not distances or any(type(x) not in (int, float) or not math.isfinite(x) or x < 0
                            for x in distances):
        raise ValueError("invalid RMSD")
    return min(distances[:top]) < 2.0


def validate_seeds(seeds):
    # Equal Python numbers can spell different keys, e.g. 1, True and 1.0.
    if (not isinstance(seeds, list) or not seeds
            or any(type(s) is not int or not 0 <= s < 2**64 for s in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("expected a nonempty list of distinct uint64 seeds")


def effect(r, c, systems, seeds):
    """Resample whole systems with all seed-specific discordances intact."""
    validate_seeds(seeds)
    roster = {f"{name}/{s}" for name in systems for s in seeds}
    if len(roster) != len(systems) * len(seeds) or not (r | c) <= roster:
        raise ValueError("hits or systems do not match the seed roster")
    differences = [sum((f"{name}/{s}" in c) - (f"{name}/{s}" in r) for s in seeds)
                   for name in systems]
    lo, lower, hi = interval(differences, len(seeds))
    return dict(reference=len(r), candidate=len(c), gained=sorted(c-r), lost=sorted(r-c),
                delta=(len(c)-len(r))/(len(systems)*len(seeds)),
                percentile95=[lo, hi], one_sided_lower95=lower)


def compare(left, right, seeds):
    validate_seeds(seeds)
    requested = sorted(seeds)
    if not left or left.keys() != right.keys():
        raise ValueError("unmatched systems")
    systems = {}
    for k in sorted(left):
        a, b = left[k], right[k]
        name, _, seed = k.rpartition("/")
        if (not name or type(a["seed"]) is not int or type(b["seed"]) is not int
                or seed != str(a["seed"]) or a["seed"] != b["seed"]
                or a["initial_rmsd"] != b["initial_rmsd"]):
            raise ValueError(f"unmatched inputs for {k}")
        systems.setdefault(name, []).append(a["seed"])
    if any(sorted(s) != requested for s in systems.values()):
        raise ValueError("incomplete seed set")
    out = dict(systems=len(systems), trials=len(left),
               reference_errors=sum("error" in r for r in left.values()),
               candidate_errors=sum("error" in r for r in right.values()))
    for top in [1, 5, 10]:
        r = {k for k in left if success(left[k], top)}
        c = {k for k in right if success(right[k], top)}
        out[f"top{top}"] = effect(r, c, systems, seeds)
    return out


def _pair(ref, candidate, *, historical):
    data = ref.read_bytes(), candidate.read_bytes()
    a, b = [json.loads(raw, object_pairs_hook=unique) for raw in data]
    validate_seeds(a["seeds"])
    validate_seeds(b["seeds"])
    if historical:
        if "rmsd" in a or "rmsd" in b:
            raise ValueError("historical replay requires two tables without RMSD tags")
    else:
        metric = rmsd_metric()
        if a.get("rmsd") != metric or b.get("rmsd") != metric:
            raise ValueError("both studies require the current RMSD method and implementation digest")
    if (a["archive"] != SHA or b["archive"] != SHA or a["manifest"] != b["manifest"]
            or a["details"].keys() != b["details"].keys() or not a["details"]
            or sorted(a["seeds"]) != sorted(b["seeds"])):
        raise ValueError("unmatched studies")
    for group, rows in a["details"].items():
        check_roster(group, {k.rpartition("/")[0] for k in rows})
    result = dict(reference=hashlib.sha256(data[0]).hexdigest(),
                  candidate=hashlib.sha256(data[1]).hexdigest(), seeds=a["seeds"],
                  groups={g: compare(a["details"][g], b["details"][g], a["seeds"])
                          for g in a["details"]})
    if historical:
        return dict(historical_unversioned=True, comparison=result)
    return dict(result, rmsd=metric)


def paired(ref, candidate):
    return _pair(ref, candidate, historical=False)


def historical_replay(ref, candidate):
    """Recompute archived statistics without certifying their hydrogen convention."""
    return _pair(ref, candidate, historical=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--historical-replay", action="store_true",
                        help="only check an existing report from two unversioned tables")
    for arg in ("ref", "candidate", "report"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.historical_replay:
        replay = historical_replay(args.ref, args.candidate)
        expected = json.dumps(replay["comparison"], sort_keys=True, allow_nan=False, indent=2) + "\n"
        if expected.encode() != args.report.read_bytes():
            raise ValueError("historical comparison differs from the archived report")
        print("Historical unversioned comparison reproduced")
    else:
        save(paired(args.ref, args.candidate), args.report)
