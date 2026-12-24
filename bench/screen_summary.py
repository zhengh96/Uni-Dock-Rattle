"""Retain aggregate per-seed metrics without distributing compound identities."""

import argparse
import json
from pathlib import Path

from bench.corpus import SCREENS, SHA, unique
from bench.pose_count import validate_pose_count
from bench.run import digest, save
from bench.screen import checked_summary


def aggregate(reference, candidate, group):
    if group not in SCREENS or reference["manifest"] != candidate["manifest"]:
        raise ValueError("different or unknown panel")
    for report in (reference, candidate):
        seeds = report["seeds"]
        if (report["failures"] != {} or report["archive"] != SHA or type(seeds) is not list
                or any(type(s) is not int or not 0 <= s < 2**64 for s in seeds)
                or len(seeds) != len(set(seeds))
                or set(report["results"]) != {f"{group}/{s}" for s in seeds}):
            raise ValueError("missing, failed, duplicate or extra trials")
    common = sorted(set(reference["seeds"]) & set(candidate["seeds"]))
    if not common:
        raise ValueError("no common seed")
    out = dict(group=group, common_seeds=common, archive=SHA, manifest=reference["manifest"])
    roster = None
    for arm, report in (("reference", reference), ("candidate", candidate)):
        out[arm] = {}
        for seed in report["seeds"]:
            panel = report["results"][f"{group}/{seed}"]
            records = panel["records"]
            keys = {k: (r["structure"], r["label"], r["original"]) for k, r in records.items()}
            if roster is None:
                roster = keys
            if keys != roster:
                raise ValueError("changed identities")
            entry = dict(records=sum(validate_pose_count(r.get("poses")) for r in records.values()))
            for field, result in checked_summary(panel).items():
                result["conflicts"] = len(result.pop("conflicting_structures"))
                entry[field] = result
            out[arm][str(seed)] = entry
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("reference", "candidate", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--group", choices=SCREENS, required=True)
    args = parser.parse_args()
    reports = [args.reference, args.candidate]
    data = [json.loads(path.read_text(), object_pairs_hook=unique) for path in reports]
    result = aggregate(*data, args.group)
    result["inputs"] = {arm: dict(report=digest(path), launcher=doc["binary"])
                        for arm, path, doc in zip(("reference", "candidate"), reports, data, strict=True)}
    save(result, args.out)
