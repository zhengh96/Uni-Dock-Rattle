"""Compare intact, closed study directories to their recorded requests."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from bench.corpus import DOCK, SCREENS, SHA, unique
from bench.run import digest, same_json, save, validate_seeds, verify_protocol, verify_result


def _snapshot(path):
    data = path.read_bytes()
    return json.loads(data, object_pairs_hook=unique), sha256(data).hexdigest()


def read(path):
    return _snapshot(path)[0]


def _is_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _check_software(record):
    if not _is_digest(record.get("binary")):
        raise ValueError("missing or invalid binary digest")
    release = record.get("release")
    if release is not None and (
            not isinstance(release, dict) or release.get("cli") != record["binary"]
            or release.get("build") not in ("rustc-development", "rattle")
            or not all(_is_digest(release.get(k)) for k in ("engine", "manifest"))):
        raise ValueError("invalid package or CLI inconsistent with binary")


def _check_job(job, systems):
    _check_software(job)
    if not _is_digest(job.get("runner")) or ("batch" in job and not _is_digest(job["batch"])):
        raise ValueError("invalid runner or batch digest")
    if "reference" in job and (job["reference"] is not True or job.get("release") is not None):
        raise ValueError("inconsistent reference identity")
    if not isinstance(job.get("seeds"), list):
        raise ValueError("invalid seed list")
    validate_seeds(job["seeds"])
    for name in ("groups", "systems"):
        values = job.get(name)
        if (not isinstance(values, list) or not values
                or any(not isinstance(k, str) or not k for k in values)
                or len(set(values)) != len(values)):
            raise ValueError(f"missing, invalid or duplicate {name}")
    groups = set(job["groups"])
    if (not groups <= set(DOCK + SCREENS) or not set(job["systems"]) <= systems.keys()
            or {k.partition("/")[0] for k in job["systems"]} != groups):
        raise ValueError("selected systems inconsistent with job groups or prepared manifest")


def _input_root(row, key, spec):
    request = row["request"]
    folder = Path(request["config"]["Inputs"]["ligand_dms_full"]).parent
    suffix = Path(key).parts
    if not folder.is_absolute() or ".." in folder.parts or folder.parts[-len(suffix):] != suffix:
        raise ValueError(f"requested input path does not belong to {key}")
    # bench.prepare.write_inputs writes the sorted grid JSON without a newline.
    grid = json.dumps(spec["grid"], sort_keys=True, allow_nan=False).encode()
    if (not all(_is_digest(spec[k]) for k in ("ligand", "receptor"))
            or request["inputs"].get("grid.json") != sha256(grid).hexdigest()):
        raise ValueError(f"invalid prepared input digests for {key}")
    return folder.parents[len(suffix) - 1]


def inventory(root, systems):
    path = root / "job.json"
    job, identity = _snapshot(path)
    _check_job(job, systems)
    expected = {f"{s}/{k}": (s, k) for s in job["seeds"] for k in job["systems"]}
    actual = {str(f.parent.relative_to(root)) for f in root.rglob("result.json")}
    if actual != expected.keys():
        raise ValueError("missing or extra trials")
    late = []
    roots = set()
    bound = 0
    records = sha256()
    for name, (seed, key) in sorted(expected.items()):
        folder = root / name
        result = folder / "result.json"
        row, result_digest = _snapshot(result)
        if "job" in row:
            if row["job"] != identity:
                raise ValueError(f"wrong job at {name}")
            bound += 1
        verify_result(folder, row)
        verify_protocol(folder, row, systems[key], seed)
        roots.add(_input_root(row, key, systems[key]))
        if len(roots) != 1:
            raise ValueError(f"mixed input roots at {name}")
        if digest(result) != result_digest:
            raise ValueError(f"result changed during review at {name}")
        if path.stat().st_mtime_ns > min((folder / "input.yaml").stat().st_mtime_ns,
                                         result.stat().st_mtime_ns):
            late.append(name)
        records.update(json.dumps([name, result_digest], separators=(",", ":")).encode() + b"\n")
    if digest(path) != identity:
        raise ValueError("manifest changed during review")
    return dict(job=identity, binary=job["binary"], release=job.get("release"),
                expected=len(expected), completed=len(actual), bound=bound,
                legacy=len(actual)-bound, late_manifest=late, result_index=records.hexdigest())


def study(manifest, runs):
    if len({r.name for r in runs}) != len(runs):
        raise ValueError("ambiguous study name")
    data, manifest_digest = _snapshot(manifest)
    if data["archive"] != SHA or data["errors"] != {}:
        raise ValueError("invalid prepared archive")
    results = {}
    for root in runs:
        summary = inventory(root, data["systems"])
        results[root.name] = summary
        print(root.name, summary["completed"], "bound", summary["bound"],
              "late", len(summary["late_manifest"]), flush=True)
    if digest(manifest) != manifest_digest:
        raise ValueError("preparation manifest changed during review")
    return dict(archive=SHA, manifest=manifest_digest, studies=results)


def _check_summary(row):
    _check_software(row)
    if not all(_is_digest(row.get(k)) for k in ("job", "result_index")):
        raise ValueError("missing or invalid job or result index")
    if any(type(row.get(k)) is not int for k in ("expected", "completed", "legacy", "bound")):
        raise ValueError("integer record totals required")
    if row["expected"] != row["completed"] or row["completed"] <= 0:
        raise ValueError("incomplete study")
    if row["legacy"] + row["bound"] != row["completed"] or min(row["legacy"], row["bound"]) < 0:
        raise ValueError("inconsistent record totals")
    late = row.get("late_manifest")
    if (not isinstance(late, list) or len(late) > row["completed"]
            or any(not isinstance(name, str) or not name for name in late)
            or len(set(late)) != len(late)):
        raise ValueError("invalid late manifest trial list")


def reconcile(reports):
    """A copy requires agreement on the job and the complete result inventory."""
    if (any(s.get("archive") != SHA or not _is_digest(s.get("manifest")) for s in reports.values())
            or len({s["manifest"] for s in reports.values()}) != 1):
        raise ValueError("inconsistent input manifest")
    rows = {}
    jobs, indices = defaultdict(list), defaultdict(set)
    for host, report in sorted(reports.items()):
        for name, row in sorted(report["studies"].items()):
            key = f"{host}/{name}"
            if key in rows:
                raise ValueError("ambiguous study name")
            _check_summary(row)
            rows[key] = row
            jobs[row["job"]].append(key)
            indices[row["result_index"]].add(row["job"])
    conflicts, late, copies, unique = [], [], {}, {}
    for names in jobs.values():
        first, *rest = names
        row = rows[first]
        if any(not same_json(rows[k], row) for k in rest) or len(indices[row["result_index"]]) != 1:
            conflicts.extend(names)
        elif row["late_manifest"]:
            late.extend(names)
        else:
            copies.update({k: first for k in rest})
            unique[first] = dict(row, admissible=row["legacy"] == 0)
    return dict(conflicts=sorted(conflicts), late=sorted(late), copies=copies,
                unique=unique, bound_unique=sum(d["bound"] for d in unique.values() if d["admissible"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    save(study(args.manifest, args.runs), args.output)
