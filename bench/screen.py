"""Blinded virtual screening. Ranks are lower-is-better on the first output pose."""

import argparse
from collections import defaultdict
from itertools import groupby
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

import numpy as np
from rdkit import Chem

from bench.corpus import SCREENS, SHA, archive, screen_data, smiles, unique
from bench.pose_count import validate_pose_count
from bench.redock import graph
from bench import run_inventory
from bench.run import config, digest, save, validate_seeds, verify_claim, verify_protocol, verify_result


def metrics(rows):
    """Rows are (score, is_active). A tied group enters at one threshold."""
    n = len(rows)
    positives = sum(hit for _, hit in rows)
    if not 0 < positives < n or not all(math.isfinite(v) and hit in (0, 1) for v, hit in rows):
        raise ValueError("need two classes, binary labels and finite scores")
    blocks = []
    good = seen = 0
    concordant = 0.0
    precision_increments = []
    for _, group in groupby(sorted(rows), key=lambda r: r[0]):
        flags = [hit for _, hit in group]
        k = sum(flags)
        size = len(flags)
        concordant += (size - k) * (good + 0.5*k)
        good += k
        seen += size
        precision_increments.append((k/positives) * (good/seen))
        blocks.append((seen, good, size, k))
    out = dict(total=n, active=positives, auroc=concordant/(positives*(n-positives)),
               average_precision=math.fsum(precision_increments), distinct_scores=len(blocks))
    for denominator in (200, 100, 20):
        count = n // denominator
        if not count:
            continue
        seen, good, size, hits = next(b for b in blocks if b[0] >= count)
        kept = size - (seen - count)
        certain = good - hits
        expected = certain + kept * hits / size
        out[f"top_{100/denominator:g}pct"] = dict(
            count=count, expected_hits=expected, low_hits=certain+max(0, kept-(size-hits)),
            high_hits=certain+min(kept, hits), ef=expected*n/(count*positives),
            benchmark_denominator_ef=expected*denominator/positives)
    return out


def summarize(records, field):
    grouped = defaultdict(list)
    raw = []
    for record in records.values():
        if record["label"] not in ("actives", "inactives"):
            raise ValueError("unknown label")
        if type(record.get(field)) not in (int, float) or not math.isfinite(record[field]):
            raise ValueError(f"invalid {field} score")
        item = record[field], int(record["label"] == "actives")
        raw.append(item)
        grouped[record["structure"]].append(item)
    conflicts = []
    distinct = []
    for structure, values in grouped.items():
        if len({v[1] for v in values}) != 1:
            conflicts.append(structure)
        else:
            distinct.append((statistics.median(v[0] for v in values), values[0][1]))
    return dict(all_records=metrics(raw), unique_nonconflicting=metrics(distinct),
                conflicting_structures=sorted(conflicts))


def checked_summary(panel):
    """Recompute both score fields and distinguish JSON booleans from numeric results."""
    expected = {field: summarize(panel["records"], field) for field in ("affinity", "pose")}
    if json.dumps(panel["summary"], sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True):
        raise ValueError("stale screening summary")
    return expected


def identities(z, group, spec):
    original = {}
    for label in ("actives", "inactives"):
        _, _, mols = screen_data(z, group, label)
        for name, mol in mols.items():
            original[label, name] = mol
    expected = {}
    for key, meta in spec["molecules"].items():
        tag = (meta["label"], meta["original"])
        if tag not in original:
            raise ValueError(f"unknown or duplicate ligand {key}")
        mol = original.pop(tag)
        if smiles(mol) != meta["structure"]:
            raise ValueError(f"identity mismatch {key}")
        expected[key] = graph(mol)
    if original:
        raise ValueError("archive ligands missing from manifest")
    return expected


def read_scores(work, spec, expected, seed, *, inputs=None, job_digest=None):
    raw = (work / "result.json").read_bytes()
    result = json.loads(raw, object_pairs_hook=unique)
    if job_digest is None:
        if "job" in result:
            raise ValueError("tagged result requires its job digest")
    elif (not isinstance(job_digest, str) or not re.fullmatch("[0-9a-f]{64}", job_digest)
          or result.get("job") != job_digest):
        raise ValueError("missing or different job for screening result")
    verify_result(work, result)
    verify_protocol(work, result, spec, seed)
    request = result["request"]
    root = Path(request["config"]["Inputs"]["ligand_dms_full"]).parent
    source = root if inputs is None else inputs
    for name in ("ligand.dms", "receptor.dms", "grid.json"):
        if digest(source / name) != request["inputs"][name]:
            raise ValueError(f"changed input digest for {name}")
    grid = json.loads((source / "grid.json").read_text(), object_pairs_hook=unique)
    if (config(root, seed, grid=grid) != request["config"] or
            any(request["config"]["Settings"][k] != v for k, v in spec["grid"].items())):
        raise ValueError("changed search protocol")
    scores = defaultdict(dict)
    for path in result["outputs"]:
        for mol in Chem.SDMolSupplier(str(work / path), removeHs=False):
            if mol is None or not np.isfinite(mol.GetConformer().GetPositions()).all():
                raise ValueError("invalid pose")
            name = mol.GetProp("ud2_molecule_name")
            if not name or name != mol.GetProp("_Name"):
                raise ValueError(f"ligand identity mismatch in {path}")
            rank = int(mol.GetProp("ud2_pose_index"))
            if name not in expected or graph(mol) != expected[name]:
                raise ValueError(f"ligand graph or atom order changed for {name}")
            if rank in scores[name]:
                raise ValueError(f"repeated rank for {name}")
            row = dict(affinity=float(mol.GetProp("vina_affinity_score")),
                       pose=float(mol.GetProp("vina_pose_score")))
            if not all(math.isfinite(v) for v in row.values()):
                raise ValueError(f"nonfinite score for {name}")
            scores[name][rank] = row
    if (type(result["ligands"]) is not int or scores.keys() != expected.keys()
            or len(scores) != result["ligands"]):
        raise ValueError("missing or extra ligands")
    limit = request["config"]["Advanced"]["num_pose"]
    total = sum(validate_pose_count(len(p), limit) for p in scores.values())
    if (type(result["records"]) is not int or total != result["records"]
            or any(set(p) != set(range(len(p))) for p in scores.values())):
        raise ValueError("missing poses")
    if digest(work / "result.json") != hashlib.sha256(raw).hexdigest():
        raise ValueError("result changed during screening review")
    return {k: dict(**spec["molecules"][k], **v[0], poses=len(v)) for k, v in scores.items()}


def check_scope(job, systems):
    if job.get("kind") != "cold-verdict-diagnostic":
        run_inventory._check_job(job, systems)
        return
    # Archived native diagnostics used a dedicated driver instead of bench.batch.
    if (job.get("release") is not False or "reference" in job
            or not all(run_inventory._is_digest(job.get(k)) for k in ("protocol", "binary", "engine"))
            or not isinstance(job.get("source"), str) or not re.fullmatch("[0-9a-f]{40}", job["source"])):
        raise ValueError("invalid diagnostic software identity")
    groups = job.get("groups")
    if (not isinstance(groups, list) or not groups or groups != job.get("systems")
            or any(k not in SCREENS or k not in systems for k in groups)
            or len(groups) != len(set(groups)) or not isinstance(job.get("seeds"), list)):
        raise ValueError("invalid diagnostic screening group or seeds")
    validate_seeds(job["seeds"])


def evaluate(args):
    raw = (args.runs / "job.json").read_bytes()
    job = json.loads(raw, object_pairs_hook=unique)
    fingerprint = hashlib.sha256(raw).hexdigest()
    legacy = args.legacy_job_sha256 is not None
    if legacy and args.legacy_job_sha256 != fingerprint:
        raise ValueError("legacy job digest mismatch")
    data = args.manifest.read_bytes()
    manifest_digest = hashlib.sha256(data).hexdigest()
    if "manifest" in job and job["manifest"] != manifest_digest:
        raise ValueError("different study manifest")
    manifest = json.loads(data, object_pairs_hook=unique)
    check_scope(job, manifest["systems"])
    groups = args.groups if args.groups is not None else job["groups"]
    seeds = args.seeds if args.seeds is not None else job["seeds"]
    if manifest["archive"] != SHA or manifest["errors"]:
        raise ValueError("invalid corpus")
    validate_seeds(seeds)
    if not groups or len(set(groups)) != len(groups) or not set(groups) <= set(job["systems"]):
        raise ValueError("missing, duplicate or unscheduled screening group")
    if not set(groups) <= set(SCREENS) & set(job["groups"]) or not set(seeds) <= set(job["seeds"]):
        raise ValueError("outside screening job")
    results = {}
    failures = {}
    with archive(args.archive) as z:
        for group in groups:
            spec = manifest["systems"][group]
            expected = identities(z, group, spec)
            for seed in seeds:
                key = f"{group}/{seed}"
                try:
                    inputs = args.inputs / group if args.inputs is not None else None
                    records = read_scores(args.runs / str(seed) / group, spec, expected, seed,
                                          inputs=inputs, job_digest=None if legacy else fingerprint)
                    summary = {field: summarize(records, field) for field in ("affinity", "pose")}
                    results[key] = dict(summary=summary, records=records)
                    print(key, summary["affinity"]["all_records"])
                except (ValueError, KeyError, RuntimeError, OSError) as exc:
                    failures[key] = str(exc)
    if len(results) + len(failures) != len(groups) * len(seeds):
        raise ValueError("incomplete screening evaluation")
    verify_claim(args.runs, fingerprint)
    if digest(args.manifest) != manifest_digest:
        raise ValueError("manifest changed during evaluation")
    save(dict(binary=job["binary"], manifest=manifest_digest, archive=SHA, seeds=seeds,
              job=fingerprint, bound=not legacy and not failures,
              results=results, failures=failures), args.out)
    if failures:
        raise SystemExit(failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("archive", "manifest", "runs", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--groups", nargs="+", choices=SCREENS)
    parser.add_argument("--seeds", nargs="+", type=int)
    parser.add_argument("--inputs", type=Path, help="root of a byte-identical copy of the prepared inputs")
    parser.add_argument("--legacy-job-sha256", help="reviewed digest for a historical job with untagged results")
    evaluate(parser.parse_args())
