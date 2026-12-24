"""Replay the frozen UDR-20261220-AST-PILOT01 analysis from two pinned reports."""

import argparse
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

from bench import physical, redock, run, run_inventory, small_panel
from bench.pose_count import validate_pose_count
from scripts import research
from scripts.research import require, text


# Exact plan bytes at 33ca2a43df29149afdd765e3d80a702cafea1bc2.
PLAN_SHA256 = "df96298fb9dae3667e571c24a0ecc73dedc52dc21ab8b5aa2d41d438415006f7"
# bench/run.py at the plan's runner_revision, 7772a6d.
RUNNER_SHA256 = "15601d57f280968b7f3ecce23a37f7121bc7182b1a5de99c69f82f94fff0c943"


def _read(path, expected):
    obj, digest = run_inventory._snapshot(path)
    require(digest == expected and isinstance(obj, dict), "changed or invalid study document")
    return obj


def _header(plan, report, arm):
    expected = dict(plan_sha256=PLAN_SHA256, endpoint=plan["endpoint"], dataset=plan["dataset"],
                    archive=plan["archive"], evaluator=run.digest(Path(small_panel.__file__)),
                    physical=run.digest(Path(physical.__file__)), rmsd=redock.rmsd_metric(),
                    config=physical.CONFIG, columns=list(physical.COLUMNS))
    require(all(report.get(k) == v for k, v in expected.items()), f"{arm} evaluation identity")
    packages = report["packages"]
    require(isinstance(packages, dict) and packages.keys() == {"posebusters", "rdkit", "numpy", "pandas"}
            and all(map(text, packages.values())) and packages["posebusters"] == "0.6.5",
            "unexpected physical environment")
    job = report["job"]
    cpu = job["affinity"]
    require(isinstance(cpu, list) and len(cpu) == 1 and type(cpu[0]) is int and cpu[0] >= 0
            and text(job["platform"]) and job["platform"].startswith("Linux-"), "single Linux CPU")
    software = plan[arm]
    proposed = dict(binary=software["binary"], runner=RUNNER_SHA256, groups=["Astex"],
                    systems=sorted("Astex/" + s for s in plan["systems"]), seeds=plan["seeds"],
                    platform=job["platform"], affinity=cpu, timeout=1800)
    if arm == "candidate":
        proposed["release"] = dict(build="rattle", cli=software["binary"], engine=software["engine"],
                                   manifest=software["manifest"])
    # bench.run.claim serializes exactly these bytes for a fresh run.
    raw = (json.dumps(proposed, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(run.same_json(job, proposed) and report["job_sha256"] == sha256(raw).hexdigest(),
            f"{arm} executable or job mismatch")
    rows = report["rows"]
    require(isinstance(rows, list) and [r["system"] for r in rows] == plan["systems"]
            and all(r["arm"] == arm for r in rows), f"{arm} trial order or identity")
    require(report["complete"] is all(r["status"] == "ok" for r in rows), "arm completion mismatch")
    yaml = [r["yaml_sha256"] for r in rows if "yaml_sha256" in r]
    require(len(yaml) == len(set(yaml)), "duplicate YAML across systems")
    return job["platform"], cpu, packages


def _trial(row, protein):
    status = row["status"]
    ok = status == "ok"
    require("error" not in row if ok else text(row.get("error")), "inconsistent trial diagnostic")
    if status == "missing":
        require(row.get("result_sha256") is None and not ({"yaml_sha256", "sdf_sha256", "initial_rmsd",
                "poses", "protein", "crystal_sha256"} & row.keys()), "data on a missing trial")
        return
    require(run_inventory._is_digest(row.get("result_sha256")), "result identity")
    if ok or status == "timeout" or "yaml_sha256" in row:
        require(run_inventory._is_digest(row.get("yaml_sha256")), "request identity")
    if "initial_rmsd" in row:
        initial = row["initial_rmsd"]
        require(type(initial) in (int, float) and math.isfinite(initial) and initial >= 0, "initial RMSD")
    if "sdf_sha256" in row:
        require(run_inventory._is_digest(row["sdf_sha256"]), "SDF identity")
    if "poses" not in row:
        require(not ok and "crystal_sha256" not in row and "protein" not in row, "missing measurements")
        return
    require(status in ("ok", "failed") and row["protein"] == protein
            and run_inventory._is_digest(row.get("crystal_sha256"))
            and {"yaml_sha256", "sdf_sha256", "initial_rmsd"} <= row.keys(), "pose identity")
    poses = row["poses"]
    require(isinstance(poses, list), "expected poses in rank order")
    validate_pose_count(len(poses))
    for pose in poses:
        physical.validate_flags(pose)
        require(set(pose["failed"] + pose["unknown"]).issubset(physical.COLUMNS), "unknown test name")
    require(ok == (not any(p["unknown"] for p in poses)), "incomplete physical checks")
    first = poses[0]
    valid = not (set(first["failed"] + first["unknown"]) - {physical.PB_RMSD})
    require(row["hit"] is (ok and valid and first["rmsd"] < 2.0), "rank-one hit mismatch")


def _compare(plan, reference, candidate):
    left = _header(plan, reference, "reference")
    right = _header(plan, candidate, "candidate")
    require(left == right, "platform, core or package versions differ")
    rows = reference["rows"] + candidate["rows"]
    counts = research.pairs(plan, rows)
    systems = dict(gained=[], lost=[], both=[], neither=[])
    net = []
    diagnostics = {}
    seen_results = set()
    for ref, cand in zip(reference["rows"], candidate["rows"], strict=True):
        code = ref["system"]
        diagnostics[code] = {}
        for row in (ref, cand):
            _trial(row, plan["proteins"][code])
            poses = row.get("poses")
            diagnostics[code][row["arm"]] = dict(status=row["status"], hit=row["hit"],
                                                 pose_count=len(poses) if poses else None,
                                                 rank_one=poses[0] if poses else None)
            if row["status"] == "ok":
                require(row["result_sha256"] not in seen_results, "duplicate successful result")
                seen_results.add(row["result_sha256"])
        for key in ("yaml_sha256", "crystal_sha256", "initial_rmsd"):
            if key in ref and key in cand:
                require(run.same_json(ref[key], cand[key]), f"unpaired {key} for {code}")
        delta = int(cand["hit"]) - int(ref["hit"])
        net.append(delta)
        category = {1: "gained", -1: "lost", 0: "both" if ref["hit"] else "neither"}[delta]
        systems[category].append(code)
    # Each ordered triple has mass 1/27. Keep ties and exact integer numerators.
    totals = sorted(map(sum, product(net, repeat=3)))
    decision = "inconclusive"
    if systems["lost"]:
        decision = "refuted"
    elif counts["complete"] and systems["both"]:
        decision = "retained_on_these_runs"
    bootstrap = dict(sorted_net_hits=totals, lower_95_pp=100 * totals[1] / 3, order=2)
    summary = dict(**counts, decision=decision, systems=systems, counts={k: len(v) for k, v in systems.items()},
                   difference_pp=100 * sum(net) / 3, bootstrap=bootstrap, scope="exploratory, these runs only",
                   platform=left[0], affinity=left[1], packages=left[2], diagnostics=diagnostics,
                   jobs=dict(reference=reference["job_sha256"], candidate=candidate["job_sha256"]))
    return dict(plan_sha256=PLAN_SHA256, endpoint=plan["endpoint"], rows=rows), summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "reference", "candidate"):
        parser.add_argument(name, type=Path)
        parser.add_argument(name + "_sha256")
    parser.add_argument("dest", type=Path)
    args = parser.parse_args(argv)
    require(args.plan_sha256 == PLAN_SHA256, "only the frozen UDR-20261220-AST-PILOT01 plan is supported")
    plan = _read(args.plan, PLAN_SHA256)
    reference = _read(args.reference, args.reference_sha256)
    candidate = _read(args.candidate, args.candidate_sha256)
    try:
        ledger, summary = _compare(plan, reference, candidate)
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("malformed pilot evidence") from exc
    args.dest.mkdir(parents=True, exist_ok=False)
    path = args.dest / "ledger.json"
    run.save(ledger, path)
    summary.update(plan_sha256=PLAN_SHA256, endpoint=plan["endpoint"], ledger_sha256=run.digest(path),
                   reference_sha256=args.reference_sha256, candidate_sha256=args.candidate_sha256,
                   analysis_sha256=run.digest(Path(__file__)))
    run.save(summary, args.dest / "summary.json")
    return 0 if summary["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
