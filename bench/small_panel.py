"""Evaluate one exploratory Astex arm, retaining every planned system and seed."""

import argparse
import hashlib
from pathlib import Path
import re
import tempfile

from bench import corpus, physical, redock, run, run_inventory
from scripts import research


ENDPOINT = ("Rank-one pose with symmetry-corrected receptor-frame heavy-atom RMSD < 2 angstrom "
            "and all 27 non-RMSD PoseBusters checks passed on that same pose")


def _study(plan, manifest, runs, inventory):
    research.design(plan)
    systems = plan["systems"]
    seeds = plan["seeds"]
    exposed = {research.system_id(x) for x in plan["accessed"]}
    if (plan["mode"] != "exploratory" or plan["endpoint"] != ENDPOINT or 0 in seeds
            or not all(re.fullmatch("[A-Z0-9]{4}", x) and x.casefold() in exposed for x in systems)):
        raise ValueError("expected exposed Astex IDs, positive seeds and the rank-one joint endpoint")
    info, dataset = run_inventory._snapshot(manifest)
    if dataset != plan["dataset"]:
        raise ValueError("changed dataset")
    if info["archive"] != corpus.SHA or info["errors"] != {}:
        raise ValueError("wrong or incomplete corpus")
    specs = {k: v for k, v in info["systems"].items() if k.startswith("Astex/")}
    corpus.check_roster("Astex", specs)
    keys = sorted("Astex/" + x for x in systems)
    if not set(keys) <= specs.keys():
        raise ValueError("unrecognized Astex system")
    expected = {f"{s}/{k}/result.json" for k in keys for s in seeds}
    if any(Path(p).name == "result.json" and p not in expected for p in inventory):
        raise ValueError("unplanned result")
    job, job_sha = run_inventory._snapshot(runs / "job.json")
    run_inventory._check_job(job, specs)
    cpu = job["affinity"]
    fields = {"binary", "runner", "groups", "seeds", "platform", "affinity", "timeout", "systems"}
    if (job_sha != inventory["job.json"] or job.keys() - {"release"} != fields or job["groups"] != ["Astex"]
            or job["systems"] != keys or not run.same_json(job["seeds"], seeds)
            or job["runner"] != run.digest(Path(run.__file__))
            or type(job["timeout"]) is not int or job["timeout"] <= 0
            or not isinstance(cpu, list) or len(cpu) != 1 or type(cpu[0]) is not int or cpu[0] < 0):
        raise ValueError("bench.run protocol, CPU or roster mismatch")
    arm = "reference"
    if "release" in job:
        release = job["release"]
        if not release or release["build"] != "rattle":
            raise ValueError("expected a Rattle package with matching launcher")
        arm = "candidate"
    return specs, job, job_sha, arm


def _measure(row, runs, spec, z, check, job_sha, timeout, roots):
    code = row["system"]
    key = "Astex/" + code
    work = runs / str(row["seed"]) / key
    path = work / "result.json"
    if not path.exists():
        row.update(status="missing", error="no result.json")
        return
    result, observed = run_inventory._snapshot(path)
    if observed != row["result_sha256"] or result["job"] != job_sha:
        raise ValueError("unbound result")
    yaml = work / "input.yaml"
    if (runs / "job.json").stat().st_mtime_ns > min(yaml.stat().st_mtime_ns, path.stat().st_mtime_ns):
        raise ValueError("late job binding")
    inputs = result["request"]["inputs"]
    if not isinstance(inputs, dict) or inputs.keys() != {"ligand.dms", "receptor.dms", "grid.json"}:
        raise ValueError("unexpected trial input set")
    run.verify_protocol(work, result, spec, row["seed"])
    roots.add(run_inventory._input_root(result, key, spec))
    row["yaml_sha256"] = run.digest(yaml)
    elapsed = result.get("elapsed_ns")
    if type(elapsed) is not int or elapsed < 0:
        raise ValueError("invalid elapsed_ns")
    # bench.run keeps str(subprocess.TimeoutExpired) without a return code.
    error = result.get("error")
    if (result.keys() == {"job", "request", "elapsed_ns", "error"} and isinstance(error, str)
            and error.startswith("Command '[")
            and error.endswith(f", 'input.yaml']' timed out after {timeout} seconds")):
        row.update(status="timeout", error="bench.run timeout")
        return
    if result.get("returncode") != 0 or "error" in result:
        raise ValueError("failed bench.run result")
    if len(result["outputs"]) != 1 or result["ligands"] != 1 or len(spec["molecules"]) != 1:
        raise ValueError("expected one ligand and one SDF")
    prefix = f"{corpus.ROOT}molecular_docking/Astex/{code}/"
    if spec["crystal"] != prefix + code + "_ligand.sdf":
        raise ValueError("wrong crystal path")
    prepared, native = redock.reference(z, spec)
    poses = redock.evaluate_system(work, spec, prepared, native, seed=row["seed"])
    row["initial_rmsd"] = redock.receptor_frame_rmsd(prepared, native)
    sdf, = result["outputs"]
    row["sdf_sha256"] = result["outputs"][sdf]
    protein = z.read(prefix + code + "_protein_cleaned.pdb")
    with tempfile.TemporaryDirectory() as tmp:
        crystal = Path(tmp) / f"{code}.sdf"
        rec = Path(tmp) / f"{code}.pdb"
        crystal.write_bytes(z.read(spec["crystal"]))
        if run.digest(crystal) != spec["crystal_sha256"]:
            raise ValueError("changed crystal")
        rec.write_bytes(protein)
        measured, names = physical.screen_file(check, work / sdf, spec, poses, rec, crystal)
        record = dict(protein=run.digest(rec), columns=names, poses=measured)
        physical.validate_record(record, poses, hashlib.sha256(protein).hexdigest())
    row.update(protein=record["protein"], poses=measured, crystal_sha256=spec["crystal_sha256"])
    if any(p["unknown"] for p in measured):
        raise ValueError("incomplete PoseBusters checks")
    row.update(status="ok", hit=measured[0]["strict_joint"])


def assess(plan_path, plan_sha, archive, manifest, runs, dest):
    plan, observed = run_inventory._snapshot(plan_path)
    if observed != plan_sha:
        raise ValueError("changed plan")
    inventory = research.inventory(runs)
    specs, job, job_sha, arm = _study(plan, manifest, runs, inventory)
    if dest.resolve().is_relative_to(runs.resolve()):
        raise ValueError("write the report outside the run directory")
    dest.mkdir(parents=True, exist_ok=False)
    rows = []
    roots = set()
    with corpus.archive(archive) as z:
        check = physical.checker()
        for code in plan["systems"]:
            key = "Astex/" + code
            for seed in plan["seeds"]:
                row = dict(system=code, seed=seed, arm=arm, status="failed", hit=False,
                           result_sha256=inventory.get(f"{seed}/{key}/result.json"))
                try:
                    _measure(row, runs, specs[key], z, check, job_sha, job["timeout"], roots)
                except (ValueError, KeyError, RuntimeError, OSError, TypeError, IndexError) as exc:
                    row["error"] = f"{type(exc).__name__}: {exc}"
                rows.append(row)
    if len(roots) > 1:
        raise ValueError("mixed input roots in one serial job")
    if (run.digest(plan_path) != plan_sha or run.digest(manifest) != plan["dataset"]
            or research.inventory(runs) != inventory):
        raise ValueError("study changed during evaluation")
    report = dict(plan_sha256=plan_sha, endpoint=ENDPOINT, dataset=plan["dataset"], archive=corpus.SHA,
                  job_sha256=job_sha, job=job, evaluator=run.digest(Path(__file__)),
                  physical=run.digest(Path(physical.__file__)), rmsd=redock.rmsd_metric(),
                  config=physical.CONFIG, columns=list(physical.COLUMNS),
                  packages={k: physical.version(k) for k in ("posebusters", "rdkit", "numpy", "pandas")},
                  rows=rows, complete=all(r["status"] == "ok" for r in rows))
    run.save(report, dest / "report.json")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("plan_sha256")
    for name in ("archive", "manifest", "runs", "dest"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args(argv)
    report = assess(args.plan, args.plan_sha256, args.archive, args.manifest, args.runs, args.dest)
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
