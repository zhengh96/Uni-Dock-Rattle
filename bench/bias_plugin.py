"""External, test-only BACE bias workflow with a DMS/SDF energy audit."""

import argparse
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import subprocess

from rdkit import Chem
import yaml


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def recompute(xyz, elements, rows):
    if not rows or len(elements) != len(xyz):
        raise ValueError("empty bias or incomplete coordinates")
    terms, amplitudes = [], []
    for i, x, y, z, strength in rows:
        if i not in range(len(xyz)) or not all(map(math.isfinite, (x, y, z, strength, *xyz[i]))):
            raise ValueError("invalid bias row")
        weight = .1 if elements[i] == 1 else 30.
        amplitude = .3 * weight * strength
        r = math.dist(xyz[i], (x, y, z))
        terms.append(amplitude / (1 + math.exp(3 * (1 - r))))
        amplitudes.append(abs(amplitude))
    return math.fsum(terms), .0005 + .75 * math.sqrt(3) * .00005 * math.fsum(amplitudes)


def read(path):
    (mol,) = Chem.SDMolSupplier(str(path), removeHs=False)
    if mol is None:
        raise ValueError(f"unreadable molecule {path.name}")
    return mol


def inputs(source):
    case = source / "examples/constraint_docking/automatic_atom_mapping"
    return case / "CAT-13a.sdf", case / "reference.sdf", case / "Bace.pdb"


def prepare(source, dest):
    from ud2align import __version__
    from ud2align.aligner import HBondAligner
    from tests import test_ud2align_bias as upstream

    if __version__ != "2.0.1" or not Path(upstream.__file__).resolve().is_relative_to(source):
        raise ValueError("unexpected plugin or preprocessing helpers")
    dest.mkdir(parents=True, exist_ok=False)
    query, template, receptor = inputs(source)
    mol, ref = read(query), read(template)
    center = ref.GetConformer().GetPositions().mean(axis=0).tolist()
    matrix = HBondAligner().compute_matrix(mol, ref)
    prep = dest / "prep"
    prep.mkdir()
    lig, rec = upstream.prepare_enriched_dms(str(receptor), str(query), center, str(prep))
    anchors = upstream._inject_bias_and_translate(lig, mol, ref, matrix)
    if anchors <= 0:
        raise ValueError("no atomic biases injected")
    record = dict(version=__version__, anchors=int(anchors), center=center,
                  source={p.name: sha(p) for p in (query, template, receptor)},
                  inputs={str(Path(p).resolve()): sha(Path(p)) for p in (lig, rec)},
                  ligand=str(Path(lig).resolve()), receptor=str(Path(rec).resolve()))
    (dest / "prepared.json").write_text(json.dumps(record, indent=2, allow_nan=False))
    print("atomic biases", anchors)


def run(source, prep, dest, exe):
    from tests import test_ud2align_bias as upstream

    record = json.loads((prep / "prepared.json").read_text())
    if not Path(upstream.__file__).resolve().is_relative_to(source):
        raise ValueError("unexpected helper")
    if record["source"] != {p.name: sha(p) for p in inputs(source)}:
        raise ValueError("changed example")
    query, template, _ = inputs(source)
    mol, ref = read(query), read(template)
    lig, rec = record["ligand"], record["receptor"]
    with closing(sqlite3.connect(Path(lig).as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("SELECT atom_id, ref_x, ref_y, ref_z, v_set FROM ud2_bias ORDER BY rowid").fetchall()
    if len(rows) != record["anchors"]:
        raise ValueError("unexpected number of injected rows")
    report = dict(version=record["version"], source=record["source"], anchors=len(rows),
                  dms=[record["inputs"][p] for p in (lig, rec)], launcher=sha(exe), results={})
    if exe.read_bytes()[:4] != b"\x7fELF":
        root = exe.parents[1]
        manifest = root / "manifest.json"
        pkg = json.loads(manifest.read_text())
        if (not {"bin/ud2", "libexec/dock"} <= pkg["sha256"].keys() or
                any(sha(root / p) != digest for p, digest in pkg["sha256"].items())):
            raise ValueError("unexpected staged package")
        report.update(build=pkg["build"], manifest=sha(manifest), engine=sha(root / "libexec/dock"))
    passed = True
    dest.mkdir(parents=True, exist_ok=False)
    for mode in ("align", "no"):
        if any(sha(Path(p)) != digest for p, digest in record["inputs"].items()):
            raise ValueError("changed DMS input")
        work = dest / mode
        work.mkdir()
        cfg = dict(
            Inputs=dict(ligand_dms_full=lig, receptor_dms_full=rec),
            Settings=dict(task="screen", search_mode="free", decomp=True, constraint_docking=False,
                          size_x=30., size_y=30., size_z=30.,
                          **dict(zip(("center_x","center_y","center_z"), record["center"], strict=True))),
            Advanced=dict(seed=181129, exhaustiveness=128, randomize=True, mc_steps=40,
                          opt_steps=15, refine_steps=5, num_pose=1, tor_lib=True, bias=mode,
                          bias_k=.3, ff_minimize_steps=0, ligand_dms=lig, protein_dms=rec),
            Hardware=dict(ncpu=1), Outputs=dict(dir="out"))
        (work / "input.yaml").write_text(yaml.safe_dump(cfg))
        with (work / "console.log").open("wb") as log:
            subprocess.run([exe, "input.yaml"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=1800)
        (sdf,) = (work / "out").glob("*.sdf")
        pose = read(sdf)
        elements = [a.GetAtomicNum() for a in pose.GetAtoms()]
        if elements != [a.GetAtomicNum() for a in mol.GetAtoms()]:
            raise ValueError("atom sequence changed")
        xyz = pose.GetConformer().GetPositions()
        total, bound = recompute(xyz, elements, rows)
        distances = upstream._best_hbond_distances(mol, ref, xyz)
        if not distances:
            raise ValueError("no matching H-bond features")
        result = dict(sdf=sha(sdf), score=float(pose.GetProp("vina_pose_score")), recomputed=total,
                      matches={str(i):[int(j), float(d), role] for i,(j,d,role) in distances.items()})
        if mode == "align":
            reported = float(pose.GetProp("ud2_bias_energy"))
            result.update(reported=reported, residual=abs(total-reported), allowance=bound)
            passed = abs(total-reported) <= bound
        elif pose.HasProp("ud2_bias_energy"):
            raise ValueError("unexpected bias in control")
        report["results"][mode] = result
        (dest / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n")
        print(mode, result["score"], result.get("residual"), len(distances), flush=True)
    if not passed:
        raise ValueError("bias energy outside the output precision allowance")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("prep", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--dest", type=Path)
    args = parser.parse_args()
    if (args.binary is None) != (args.dest is None):
        parser.error("supply --binary and --dest together")
    if args.binary is None:
        prepare(args.source.resolve(strict=True), args.prep.resolve())
    else:
        run(args.source.resolve(strict=True), args.prep.resolve(strict=True),
            args.dest.resolve(), args.binary.resolve(strict=True))
