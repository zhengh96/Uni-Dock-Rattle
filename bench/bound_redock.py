"""Evaluate an intact completed job and bind an independent table to its record index."""
from argparse import ArgumentParser, Namespace
import math
from pathlib import Path

from rdkit import rdBase

from bench import corpus, pose_count, redock, run, run_inventory
from bench.run import digest, save
from bench.run_inventory import read


def checkpoint(root, manifest, previous=None):
    report = run_inventory.study(manifest, [root])
    row = report["studies"][root.name]
    if row["bound"] != row["expected"] or row["late_manifest"]:
        raise ValueError("missing or late job binding")
    state = dict(row, manifest=report["manifest"])
    if previous is not None and not run.same_json(state, previous):
        raise ValueError("records changed during evaluation")
    return state


def _sources():
    modules = corpus, pose_count, redock, run, run_inventory
    sources = {m.__name__: digest(Path(m.__file__)) for m in modules}
    sources["bench.bound_redock"] = digest(Path(__file__))
    return sources


def _measurement(record, field):
    value = record.get(field) if isinstance(record, dict) else None
    return type(value) in (int, float) and math.isfinite(value) and (
        field not in ("rmsd", "initial_rmsd") or value >= 0)


def _check_table(table, job, state):
    data = read(table)
    header = dict(archive=corpus.SHA, binary=state["binary"], manifest=state["manifest"],
                  seeds=job["seeds"], rmsd=redock.rmsd_metric())
    if not run.same_json({key: data.get(key) for key in header}, header):
        raise ValueError("evaluation table does not match job, inputs or RMSD metric")
    details = data.get("details")
    if not isinstance(details, dict) or set(details) != set(job["groups"]):
        raise ValueError("wrong evaluation groups")
    summary = {}
    for group, rows in details.items():
        expected = {f"{key}/{seed}": seed for key in job["systems"] if key.startswith(group + "/")
                    for seed in job["seeds"]}
        if not isinstance(rows, dict) or rows.keys() != expected.keys():
            raise ValueError("missing or extra evaluation trials")
        for key, row in rows.items():
            if (not _measurement(row, "initial_rmsd") or "error" in row
                    or not run.same_json(row.get("seed"), expected[key])
                    or not isinstance(row.get("poses"), list)):
                raise ValueError(f"invalid evaluation for {key}")
            pose_count.validate_pose_count(len(row["poses"]))
            if not all(_measurement(pose, field) for pose in row["poses"]
                       for field in ("rmsd", "pose_score", "affinity")):
                raise ValueError(f"invalid pose measurement for {key}")
        summary[group] = redock.summarize(rows.values())
    if not run.same_json(data.get("summary"), summary):
        raise ValueError("evaluation summary differs from the ranked poses")


def evaluate(archive, manifest, runs, dest):
    sources = _sources()
    before = checkpoint(runs, manifest)
    job = read(runs / "job.json")
    for group in job["groups"]:
        corpus.check_roster(group, [k for k in job["systems"] if k.startswith(group + "/")])
    dest.mkdir(parents=True, exist_ok=False)
    table = dest / "evaluation.json"
    redock.evaluate(Namespace(archive=archive, manifest=manifest, runs=runs, output=table,
                              seeds=None, groups=None))
    table_sha = digest(table)
    _check_table(table, job, before)
    checkpoint(runs, manifest, before)
    if sources != _sources() or table_sha != digest(table):
        raise ValueError("evaluator or table changed during verification")
    save(dict(records=before, sources=sources, rdkit=rdBase.rdkitVersion, table=table_sha),
         dest / "binding.json")


if __name__ == "__main__":
    parser = ArgumentParser()
    for name in ("archive", "manifest", "runs", "dest"):
        parser.add_argument(name, type=Path)
    evaluate(**vars(parser.parse_args()))
