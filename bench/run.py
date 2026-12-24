"""Run one engine on the common inputs. No labels or reference poses enter the process."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import time

from rdkit import Chem
import yaml

from bench.corpus import DOCK, SCREENS, unique
from bench.pose_count import POSE_LIMIT, validate_pose_count


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(obj, path):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, sort_keys=True, allow_nan=False, indent=2) + "\n")
    tmp.replace(path)


def same_json(left, right):
    """Match JSON types too. Python equality aliases True, 1 and 1.0."""
    return (json.dumps(left, sort_keys=True, allow_nan=False)
            == json.dumps(right, sort_keys=True, allow_nan=False))


def package(root):
    path = root / "manifest.json"
    info = json.loads(path.read_text(), object_pairs_hook=unique)
    needed = {"libexec/dock", "bin/ud2", "ud2/runner.py"}
    if not needed <= info["sha256"].keys() or info["build"] not in ("rustc-development", "rattle"):
        raise ValueError("unrecognized package")
    for key, sha in info["sha256"].items():
        if digest(root / key) != sha:
            raise ValueError(f"modified release file {key}")
    return dict(build=info["build"], manifest=digest(path),
                engine=info["sha256"]["libexec/dock"], cli=info["sha256"]["bin/ud2"])


def software(exe):
    # A symlink can sit in a release, or point to its launcher from outside.
    for path in (exe, exe.resolve(strict=True)):
        if path.parts[-2:] == ("bin", "ud2") and (path.parents[1] / "manifest.json").is_file():
            release = package(path.parents[1])
            return dict(binary=release["cli"], release=release)
    with exe.open("rb") as f:
        if f.read(4) == b"\x7fELF":
            return dict(binary=digest(exe))
    raise ValueError("use the original Linux binary or a staged CPU package with a manifest")


def config(inputs, seed, *, grid=None):
    if grid is None:
        grid = json.loads((inputs / "grid.json").read_text(), object_pairs_hook=unique)
    return {
        "Inputs": {"ligand_dms_full": str(inputs / "ligand.dms"),
                   "receptor_dms_full": str(inputs / "receptor.dms")},
        "Outputs": {"dir": "out"}, "Hardware": {"ncpu": 1},
        "Settings": dict(task="screen", search_mode="fast", angular_hbond=True,
                         **grid),
        "Advanced": dict(seed=seed, randomize=True, opt_steps=-1, refine_steps=5,
                         num_pose=POSE_LIMIT, rescore_pool=10, rmsd_limit=1.0, energy_range=5.0,
                         tor_lib=True),
    }


def verify_protocol(work, result, spec, seed):
    request = result["request"]
    if any(request["inputs"][k + ".dms"] != spec[k] for k in ("ligand", "receptor")):
        raise ValueError("changed molecular input")
    recorded = request["config"]
    root = Path(recorded["Inputs"]["ligand_dms_full"]).parent
    expected = config(root, seed, grid=spec["grid"])
    if (not same_json(recorded, expected)
            or (work / "input.yaml").read_bytes() != yaml.safe_dump(expected).encode()):
        raise ValueError("changed search protocol or YAML")


def _output_hashes(work):
    return {str(p.relative_to(work)): digest(p)
            for p in sorted((work / "out").rglob("*.sdf")) if p.is_file()}


def _pose_counts(work, outputs, *, limit):
    records = set()
    for relative in outputs:
        path = work / relative
        before = len(records)
        try:
            for mol in Chem.SDMolSupplier(str(path), removeHs=False, sanitize=False):
                if mol is None or not mol.GetNumAtoms():
                    raise ValueError("missing molecule")
                name = mol.GetProp("ud2_molecule_name")
                idx = int(mol.GetProp("ud2_pose_index"))
                if name != mol.GetProp("_Name") or not name or idx < 0 or (name, idx) in records:
                    raise ValueError(f"missing or repeated identity {name!r}, {idx}")
                if limit is not None:
                    validate_pose_count(idx + 1, limit)
                records.add((name, idx))
                for key in ("vina_pose_score", "vina_affinity_score"):
                    if not math.isfinite(float(mol.GetProp(key))):
                        raise ValueError(f"nonfinite {key}")
        except (ValueError, KeyError, RuntimeError, OSError) as exc:
            raise ValueError(f"invalid SDF record in {path}: {exc}") from exc
        if len(records) == before:
            raise ValueError(f"empty output {path}")
    names = {n for n, _ in records}
    if not names or any((n, i-1) not in records for n, i in records if i > 0):
        raise ValueError(f"missing poses or nonconsecutive ranks in {work}")
    return len(records), len(names)


def collect(work, *, limit=None):
    outputs = _output_hashes(work)
    records, ligands = _pose_counts(work, outputs, limit=limit)
    return dict(outputs=outputs, records=records, ligands=ligands)


def _verify_files(work, result):
    if type(result.get("returncode")) is not int or result["returncode"] != 0 or "error" in result:
        raise ValueError(f"previous failed run at {work}")
    outputs = result.get("outputs")
    if not isinstance(outputs, dict) or not outputs:
        raise ValueError(f"missing output manifest in {work}")
    records, ligands = result.get("records"), result.get("ligands")
    if type(records) is not int or type(ligands) is not int or not 0 < ligands <= records:
        raise ValueError(f"invalid record or ligand count in {work}")
    actual = _output_hashes(work)
    if missing := outputs.keys() - actual.keys():
        raise ValueError(f"missing output {work / min(missing)}")
    if extra := actual.keys() - outputs.keys():
        raise ValueError(f"unrecorded output {work / min(extra)}")
    for path, sha in actual.items():
        if sha != outputs[path]:
            raise ValueError(f"changed output {work / path}")


def verify_result(work, result):
    _verify_files(work, result)
    limit = None
    if "request" in result:
        limit = result["request"]["config"]["Advanced"]["num_pose"]
        validate_pose_count(1, limit)
    if _pose_counts(work, result["outputs"], limit=limit) != (result["records"], result["ligands"]):
        raise ValueError(f"record or ligand count differs from SDF files in {work}")


def claim(dest, job):
    """Bind a study before launching workers. Never adopt orphaned results."""
    dest.mkdir(parents=True, exist_ok=True)
    manifest = dest / "job.json"
    if manifest.exists():
        data = manifest.read_bytes()
        if not same_json(json.loads(data, object_pairs_hook=unique), job):
            raise ValueError("different engine, protocol or environment in existing directory")
    else:
        if any(dest.rglob("result.json")):
            raise ValueError("unattributed results in an existing study directory")
        data = (json.dumps(job, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()
        with manifest.open("xb") as stream:
            stream.write(data)
    return hashlib.sha256(data).hexdigest()


def verify_claim(dest, fingerprint):
    if digest(dest / "job.json") != fingerprint:
        raise ValueError("job changed during the study")


def _input_hashes(inputs):
    return {name: digest(inputs / name) for name in ("ligand.dms", "receptor.dms", "grid.json")}


def execute(binary, inputs, work, seed, timeout, *, job_digest):
    if not isinstance(job_digest, str) or not re.fullmatch("[0-9a-f]{64}", job_digest):
        raise ValueError("missing or invalid job digest")
    cfg = config(inputs, seed)
    request = dict(config=cfg, inputs=_input_hashes(inputs))
    yaml_bytes = yaml.safe_dump(cfg).encode()
    file = work / "result.json"
    if file.exists():
        result = json.loads(file.read_text(), object_pairs_hook=unique)
        if result.get("job") != job_digest:
            raise ValueError(f"result has a missing or different job in {work}")
        if not same_json(request, result["request"]):
            raise ValueError(f"changed inputs for {work}")
        if (work / "input.yaml").read_bytes() != yaml_bytes:
            raise ValueError(f"changed YAML for {work}")
        verify_result(work, result)
        return result
    work.mkdir(parents=True, exist_ok=False)
    (work / "input.yaml").write_bytes(yaml_bytes)
    result = dict(request=request, job=job_digest)
    with (work / "console.log").open("wb") as log:
        start = time.perf_counter_ns()
        try:
            run = subprocess.run([binary, "input.yaml"], stdout=log, stderr=log, cwd=work,
                                 env=dict(os.environ, OMP_NUM_THREADS="1"), timeout=timeout)
            result["returncode"] = run.returncode
        except subprocess.TimeoutExpired as exc:
            result["error"] = str(exc)
        result["elapsed_ns"] = time.perf_counter_ns() - start
    if result.get("returncode") == 0:
        try:
            if _input_hashes(inputs) != request["inputs"]:
                raise ValueError("changed inputs during launch")
            if (work / "input.yaml").read_bytes() != yaml_bytes:
                raise ValueError("changed YAML during launch")
            result.update(collect(work, limit=cfg["Advanced"]["num_pose"]))
        except (ValueError, KeyError, RuntimeError, OSError) as exc:
            result["error"] = str(exc)
    save(result, file)
    # Fresh counts came from collect above. Confirm that the same files remain.
    _verify_files(work, result)
    return result


def validate_seeds(seeds):
    if (not seeds or any(type(s) is not int or not 0 <= s < 2**64 for s in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("choose distinct uint64 seeds")


def run(args):
    exe = args.binary.absolute()
    root = args.inputs.resolve(strict=True)
    batches = sorted(p.parent for p in root.rglob("grid.json")
                     if p.relative_to(root).parts[0] in args.groups)
    if {p.relative_to(root).parts[0] for p in batches} != set(args.groups):
        raise ValueError("a requested panel is absent")
    validate_seeds(args.seeds)
    if not args.groups or len(set(args.groups)) != len(args.groups):
        raise ValueError("select distinct groups")
    observed = software(exe)
    job = dict(**observed, runner=digest(Path(__file__)), groups=args.groups,
               seeds=args.seeds, platform=platform.platform(), affinity=sorted(os.sched_getaffinity(0)),
               timeout=args.timeout, systems=[str(p.relative_to(root)) for p in batches])
    fingerprint = claim(args.dest, job)
    failed = 0
    for seed in args.seeds:
        for inputs in batches:
            key = inputs.relative_to(root)
            if software(exe) != observed:
                raise ValueError("software changed during run")
            try:
                stats = execute(exe.resolve(strict=True), inputs, args.dest / str(seed) / key, seed, args.timeout,
                                job_digest=fingerprint)
                print(seed, key, stats["ligands"], stats["records"], flush=True)
            except (ValueError, FileExistsError) as exc:
                failed += 1
                print(seed, key, str(exc), flush=True)
    if software(exe) != observed:
        raise ValueError("software changed during run")
    verify_claim(args.dest, fingerprint)
    print(f"{failed} failed of {len(args.seeds)*len(batches)} runs", flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("inputs", type=Path, help="the inputs subdirectory of a prepared corpus")
    parser.add_argument("dest", type=Path)
    parser.add_argument("--groups", nargs="+", choices=DOCK + SCREENS, default=DOCK)
    parser.add_argument("--seeds", nargs="+", type=int, default=[1234567, 20261219, 77237])
    parser.add_argument("--timeout", type=int, default=3600)
    run(parser.parse_args())
