"""Compare two repeated Astex studies without redistributing molecular data."""
import argparse
from pathlib import Path
import re

import yaml

from bench.corpus import SHA, check_roster
from bench.paired import paired
from bench.pose_count import POSE_LIMIT, validate_pose_count
from bench.run import digest, same_json, save, validate_seeds, verify_result
from bench.run_inventory import read


def compare_files(a, b, seed, *, jobs=None):
    """Compare raw files. A new report always supplies both job digests."""
    validate_seeds([seed])
    results = []
    for i, root in enumerate((a, b)):
        data = read(root / "result.json")
        if jobs is not None and data.get("job") != jobs[i]:
            raise ValueError("missing or incorrect job digest")
        if (data["ligands"] != 1 or data["records"] < 1 or len(data["outputs"]) != 1
                or not all(re.fullmatch(r"out/[^/]+\.sdf", p) for p in data["outputs"])):
            raise ValueError("expected one single-ligand output")
        verify_result(root, data)
        cfg = data["request"]["config"]
        if not same_json(cfg["Advanced"]["seed"], seed):
            raise ValueError("incorrect seed")
        if cfg["Advanced"]["num_pose"] != POSE_LIMIT:
            raise ValueError("unexpected num_pose for Astex")
        if (root / "input.yaml").read_bytes() != yaml.safe_dump(cfg).encode():
            raise ValueError("changed YAML")
        results.append(data)
    left, right = results
    if not same_json(left["request"], right["request"]):
        raise ValueError("changed request")
    return dict(previous=next(iter(left["outputs"].values())),
                current=next(iter(right["outputs"].values())),
                counts=[r["records"] for r in results])


def trials(job):
    validate_seeds(job["seeds"])
    if job["groups"] != ["Astex"] or job["seeds"] != [1234567, 20261219, 77237]:
        raise ValueError("unexpected replication panel or seeds")
    check_roster("Astex", job["systems"])
    return [(f"{key}/{seed}", Path(str(seed)) / key, seed)
            for key in job["systems"] for seed in job["seeds"]]


def verify(report, previous_table, old_job, new_job, *, current_table=None):
    """Replay the archived equal tables, or check two current evaluations."""
    a, b = read(old_job), read(new_job)
    table = read(previous_table)
    if current_table is None:
        if "rmsd" in table:
            raise ValueError("historical replication requires an unversioned RMSD table")
        current_table = previous_table
        current = table
    else:
        paired(previous_table, current_table)
        current = read(current_table)
    rows = table["details"]["Astex"]
    panel = trials(a)
    if (panel != trials(b) or a["release"]["engine"] == b["release"]["engine"]
            or any(job["release"]["cli"] != job["binary"] for job in (a, b))
            or report["jobs"] != [digest(old_job), digest(new_job)]
            or table["archive"] != SHA or not same_json(table["seeds"], a["seeds"])
            or not same_json(current["seeds"], b["seeds"])
            or table["binary"] != a["binary"] or current["binary"] != b["binary"]
            or a["binary"] != b["binary"] or set(table["details"]) != {"Astex"}
            or report["tables"] != [digest(previous_table), digest(current_table)]
            or set(report["files"]) != set(rows) or set(rows) != {k for k, _, _ in panel}):
        raise ValueError("replication identity mismatch")
    changed = 0
    for name, entry in report["files"].items():
        records = rows[name], current["details"]["Astex"][name]
        if any("error" in row or not isinstance(row.get("poses"), list) for row in records):
            raise ValueError(f"missing or failed evaluation for {name}")
        counts = [validate_pose_count(len(row["poses"])) for row in records]
        if (not same_json(entry.get("counts"), counts)
                or not all(isinstance(entry.get(k), str) and re.fullmatch("[0-9a-f]{64}", entry[k])
                           for k in ("previous", "current"))):
            raise ValueError(f"invalid pose record for {name}")
        same = entry["previous"] == entry["current"]
        if same and not same_json(*records):
            raise ValueError(f"identical output produced different evaluations for {name}")
        changed += not same
    if not changed and report["tables"][0] != report["tables"][1]:
        raise ValueError("identical outputs produced different evaluation tables")
    return len(rows), changed


def compare(previous, current, old_table, new_table):
    jobs = previous / "job.json", current / "job.json"
    identities = list(map(digest, jobs))
    files = {key: compare_files(previous / path, current / path, seed, jobs=identities)
             for key, path, seed in trials(read(jobs[1]))}
    report = dict(jobs=identities, tables=[digest(old_table), digest(new_table)], files=files)
    verify(report, old_table, *jobs, current_table=new_table)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("previous", "current", "old_table", "new_table", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    save(compare(args.previous, args.current, args.old_table, args.new_table), args.output)
