"""PoseBusters redock and independent strict RMSD, joined on the same pose."""

import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
from importlib.resources import files
import json
from pathlib import Path
import tempfile

import numpy as np
from rdkit import Chem
import yaml

from bench.corpus import DOCK, SHA, archive, check_roster, unique
from bench.redock import evaluate_system, reference, rmsd_metric
from bench.run import digest, save


CONFIG = "4d551d898ff29a404f16e02ad5a7a2d4235e6b7b14e9a3e27f7c66b4d16b2da9"
PB_RMSD = "rmsd_≤_2å"
COLUMNS = (
    "mol_pred_loaded", "mol_true_loaded", "mol_cond_loaded", "sanitization", "inchi_convertible",
    "all_atoms_connected", "no_radicals", "molecular_formula", "molecular_bonds",
    "double_bond_stereochemistry", "tetrahedral_chirality", "bond_lengths", "bond_angles",
    "internal_steric_clash", "aromatic_ring_flatness", "non-aromatic_ring_non-flatness",
    "double_bond_flatness", "internal_energy", "protein-ligand_maximum_distance",
    "minimum_distance_to_protein", "minimum_distance_to_organic_cofactors",
    "minimum_distance_to_inorganic_cofactors", "minimum_distance_to_waters",
    "volume_overlap_with_protein", "volume_overlap_with_organic_cofactors",
    "volume_overlap_with_inorganic_cofactors", "volume_overlap_with_waters", PB_RMSD,
)


def checker():
    from posebusters import PoseBusters

    data = files("posebusters").joinpath("config", "redock.yml").read_bytes()
    if version("posebusters") != "0.6.5" or hashlib.sha256(data).hexdigest() != CONFIG:
        raise ValueError("unexpected redock configuration")
    cfg = yaml.safe_load(data)
    for module in cfg["modules"]:
        if module["function"] == "energy_ratio":
            module["parameters"]["num_threads"] = 1
    return PoseBusters(config=cfg, max_workers=0)


def classify(tests, rmsd):
    if not np.isfinite(rmsd) or rmsd < 0:
        raise ValueError("invalid measured RMSD")
    failed, unknown = [], []
    for k, value in tests.items():
        if value is None or (isinstance(value, float) and np.isnan(value)):
            unknown.append(k)
        elif not isinstance(value, (bool, np.bool_)):
            raise ValueError(f"nonboolean test {k} = {value!r}")
        elif not value:
            failed.append(k)
    if PB_RMSD not in tests or len(tests) != 28:
        raise ValueError("unexpected PoseBusters columns")
    valid = not ((set(failed) | set(unknown)) - {PB_RMSD})
    return dict(rmsd=rmsd, valid=valid, strict_joint=valid and rmsd < 2.0,
                pb_joint=not (failed or unknown), failed=failed, unknown=unknown)


def screen_file(check, output, info, poses, rec, crystal):
    raw = list(Chem.SDMolSupplier(str(output), removeHs=False, sanitize=False))
    result = check.bust(output, crystal, rec)
    if not result.columns.is_unique or len(raw) != len(poses) or len(result) != len(raw):
        raise ValueError("ambiguous PoseBusters input or table")
    checked = {}
    for (source, name, i), tests in result.iterrows():
        if (source != str(output) or not 0 <= i < len(raw) or raw[i] is None
                or name != raw[i].GetProp("_Name") or name not in info["molecules"]):
            raise ValueError("file, position or ligand name mismatch")
        rank = int(raw[i].GetProp("ud2_pose_index"))
        if rank in checked or not 0 <= rank < len(poses):
            raise ValueError("duplicate or invalid rank")
        checked[rank] = classify(tests.to_dict(), poses[rank]["rmsd"])
    return [checked[k] for k in range(len(poses))], list(result.columns)


def validate_flags(pose):
    missing = pose["unknown"]
    failed = pose["failed"]
    if (type(pose["rmsd"]) not in (int, float) or not np.isfinite(pose["rmsd"])
            or pose["rmsd"] < 0 or not isinstance(missing, list) or not isinstance(failed, list)
            or len(set(missing + failed)) != len(missing) + len(failed)):
        raise ValueError("invalid physical evidence")
    bad = set(missing + failed)
    valid = not (bad - {PB_RMSD})
    if (pose["valid"] is not valid or pose["pb_joint"] is not (not bad)
            or pose["strict_joint"] is not (valid and pose["rmsd"] < 2.0)):
        raise ValueError("inconsistent physical decision")


def validate_record(record, poses, protein):
    if (record["columns"] != list(COLUMNS) or record["protein"] != protein
            or not poses or len(record["poses"]) != len(poses)):
        raise ValueError("changed columns, protein or pose count")
    for row, pose in zip(record["poses"], poses, strict=True):
        validate_flags(row)
        if (row["rmsd"] != pose["rmsd"]
                or not set(row["failed"] + row["unknown"]).issubset(COLUMNS)):
            raise ValueError("changed rank, RMSD or test name")


def summarize(records):
    failed, unknown = Counter(), Counter()
    rows = [r["poses"] for r in records.values()]
    for poses in rows:
        for p in poses:
            validate_flags(p)
            failed.update(p["failed"])
            unknown.update(p["unknown"])
    result = dict(expected=len(records), poses=sum(map(len, rows)), failed_checks=dict(failed),
                  unknown_checks=dict(unknown))
    for top in (1, 5, 10):
        counts = {metric: sum(any(p[metric] for p in ps[:top]) for ps in rows)
                  for metric in ("valid", "strict_joint", "pb_joint")}
        counts["strict"] = sum(any(p["rmsd"] < 2.0 for p in ps[:top]) for ps in rows)
        result[f"top{top}"] = counts
    return result


def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def verify_report(report, protocol, records):
    summary = summarize(records)
    if (report["protocol"] != protocol or report["records"] != records
            or report["columns"] != list(COLUMNS) or report["summary"] != summary
            or summary["unknown_checks"]):
        raise ValueError("physical report differs from verified records or contains missing tests")
    return summary


def study(args):
    info, job = read_json(args.manifest), read_json(args.runs / "job.json")
    if (info["archive"] != SHA or info["errors"] or args.group not in job["groups"]
            or args.seed not in job["seeds"]):
        raise ValueError("study, panel or seed mismatch")
    systems = {k:v for k,v in info["systems"].items() if k.startswith(args.group + "/")}
    check_roster(args.group, systems)
    if not systems or set(systems) != {k for k in job["systems"] if k.startswith(args.group + "/")}:
        raise ValueError("missing or extra systems")
    audit = args.audit is not None
    if not audit:
        args.dest.mkdir(parents=True, exist_ok=True)
    path = args.dest / "protocol.json"
    script = digest(Path(__file__))
    protocol = dict(config=CONFIG, archive=SHA, script=digest(args.producer) if audit else script,
                    manifest=digest(args.manifest), job=digest(args.runs / "job.json"),
                    seed=args.seed, group=args.group, rmsd=rmsd_metric(),
                    packages={k:version(k) for k in ("posebusters","rdkit","numpy","pandas")})
    if (audit or path.exists()) and read_json(path) != protocol:
        raise ValueError("different study in the output directory")
    if not audit:
        save(protocol, path)
    checks, columns = {}, None
    check = checker()
    with archive(args.archive) as z, tempfile.TemporaryDirectory() as tmp:
        for key, spec in sorted(systems.items()):
            code = key.split("/")[1]
            work = args.runs / str(args.seed) / key
            previous = read_json(work / "result.json")
            (sdf,) = previous["outputs"]
            identity = digest(work / "result.json")
            prepared, native = reference(z, spec)
            poses = evaluate_system(work, spec, prepared, native, seed=args.seed)
            protein = spec["crystal"].rsplit("/", 1)[0] + f"/{code}_protein_cleaned.pdb"
            rec_data = z.read(protein)
            cache = args.dest / f"{code}.json"
            if audit or cache.exists():
                result = read_json(cache)
                if result["identity"] != identity or result["protocol"] != digest(path):
                    raise ValueError(f"changed run or test settings for {key}")
            else:
                crystal, rec = Path(tmp) / f"{code}.sdf", Path(tmp) / f"{code}.pdb"
                crystal.write_bytes(z.read(spec["crystal"]))
                if digest(crystal) != spec["crystal_sha256"]:
                    raise ValueError(f"reference changed for {key}")
                rec.write_bytes(rec_data)
                measurements, names = screen_file(check, work / sdf, spec, poses, rec, crystal)
                result = dict(identity=identity, protocol=digest(path), protein=digest(rec),
                              columns=names, poses=measurements)
            validate_record(result, poses, hashlib.sha256(rec_data).hexdigest())
            if not audit and not cache.exists():
                save(result, cache)
            if columns is not None and columns != result["columns"]:
                raise ValueError("inconsistent test outputs")
            columns = result["columns"]
            checks[key] = {k:v for k,v in result.items() if k not in ("columns","protocol")}
            print(key, len(result["poses"]), result["poses"][0]["failed"], flush=True)
    report = args.dest / "report.json"
    if audit:
        summary = verify_report(read_json(report), protocol, checks)
        save(dict(report=digest(report), validator=script, protocol=protocol, summary=summary,
                  recomputed="roster, run and file identities, RMSDs, joint decisions and counts",
                  reused="archived PoseBusters failed and unknown check names"), args.audit)
    else:
        summary = summarize(checks)
        save(dict(protocol=protocol, columns=columns, summary=summary, records=checks), report)
    print(summary)
    if summary["unknown_checks"]:
        raise SystemExit("missing physical test results")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("archive","manifest","runs","dest"):
        p.add_argument(name, type=Path)
    p.add_argument("--group", required=True, choices=DOCK)
    p.add_argument("--seed", required=True, type=int)
    p.add_argument("--audit", type=Path, help="verify a completed study and write a new external audit")
    p.add_argument("--producer", type=Path, help="original physical.py used to generate that study")
    args = p.parse_args()
    if (args.audit is None) != (args.producer is None):
        p.error("use --audit and --producer together")
    if args.audit is not None and (args.audit.exists() or args.audit.resolve().is_relative_to(args.dest.resolve())):
        p.error("choose a fresh audit file outside the original study")
    study(args)
