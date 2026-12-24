"""Evaluate each permutation of one real five-row table on a fixed pose."""

import argparse
from contextlib import closing
from itertools import groupby, permutations
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess

import yaml

from bench.bias_plugin import read, recompute, sha


def final_runs(rows):
    runs = {i: list(g) for i, g in groupby(rows, lambda row: row[0])}
    return [row for group in runs.values() for row in group]


def run(prepared, config, exe, dest):
    inputs = json.loads((prepared / "prepared.json").read_text())
    if any(sha(Path(p)) != digest for p, digest in inputs["inputs"].items()):
        raise ValueError("changed prepared inputs")
    source = Path(inputs["ligand"])
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as db:
        data = db.execute("select atom_id,ref_x,ref_y,ref_z,v_set,r from ud2_bias order by rowid").fetchall()
    if len(data) != 5 or [r[0] for r in data] != [3, 3, 4, 4, 21]:
        raise ValueError("unexpected starting table")
    cfg = yaml.safe_load(config.read_text())
    cfg["Settings"]["task"] = "score"
    if cfg["Advanced"]["bias"] != "align" or cfg["Advanced"]["bias_k"] != .3:
        raise ValueError("incorrect bias")
    cfg["Inputs"]["receptor_dms_full"] = cfg["Advanced"]["protein_dms"] = inputs["receptor"]
    cfg["Inputs"]["ligand_dms_full"] = cfg["Advanced"]["ligand_dms"] = "ligand.dms"
    cfg["Outputs"]["dir"] = "out"
    dest.mkdir(parents=True, exist_ok=False)
    trials = []
    report = dict(input=sha(source), launcher=sha(exe), trials=trials)
    if exe.read_bytes()[:4] != b"\x7fELF":
        root = exe.parents[1]
        manifest = root / "manifest.json"
        hashes = json.loads(manifest.read_text())["sha256"]
        if any(sha(root / p) != h for p, h in hashes.items()):
            raise ValueError("wrong package")
        report.update(manifest=sha(manifest), engine=hashes["libexec/dock"])
    geometries = set()
    for order in permutations(range(len(data))):
        token = "".join(map(str,order))
        work = dest / token
        work.mkdir()
        dbfile = work / "ligand.dms"
        shutil.copyfile(source, dbfile)
        rows = [data[i] for i in order]
        with closing(sqlite3.connect(dbfile)) as db, db:
            db.execute("delete from ud2_bias")
            db.executemany("insert into ud2_bias(atom_id,ref_x,ref_y,ref_z,v_set,r) values(?,?,?,?,?,?)", rows)
        (work / "input.yaml").write_text(yaml.safe_dump(cfg))
        with (work / "console.log").open("wb") as log:
            subprocess.run([exe,"input.yaml"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=120)
        (path,) = (work / "out").glob("*.sdf")
        pose = read(path)
        xyz = pose.GetConformer().GetPositions()
        elements = [a.GetAtomicNum() for a in pose.GetAtoms()]
        geometries.add((tuple(elements), xyz.tobytes()))
        current = float(pose.GetProp("ud2_bias_energy"))
        expected, allowance = recompute(xyz, elements, [row[:5] for row in rows])
        suffix, suffix_bound = recompute(xyz, elements, [row[:5] for row in final_runs(rows)])
        trials.append(dict(order=token, reported=current, expected=expected, allowance=allowance,
                           match=abs(current-expected) <= allowance, suffix_estimate=suffix,
                           suffix_match=abs(current-suffix) <= suffix_bound, output=sha(path)))
        if len(trials) % 10 == 0:
            print(len(trials), "results", flush=True)
    summary = dict(geometries=len(geometries), scores=len({t["reported"] for t in trials}),
                   full_matches=sum(t["match"] for t in trials),
                   last_run_matches=sum(t["suffix_match"] for t in trials))
    report["summary"] = summary
    (dest / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False, sort_keys=True)+"\n")
    print(summary, flush=True)
    if summary["geometries"] != 1 or summary["scores"] != 1 or summary["full_matches"] != 120:
        raise ValueError("fixed-pose bias row invariance failed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("prepared", "config", "binary", "dest"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    run(args.prepared, args.config, args.binary.resolve(strict=True), args.dest)
