"""SHORT01. Exposed single-ligand diagnostic, see docs/short-search-plan.md."""
import argparse
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import io
from itertools import permutations
import json
import math
import os
from pathlib import Path
import signal
import sqlite3
import struct
import subprocess
import sys

from rdkit import Chem, rdBase
import yaml

from bench.decomposition import TERMS
from examples.tyk2 import run as demo


PLAN = "3ca3cd6f1a01e6eddadce82dcec22078d84720651aff858033ba533ee43dea61"
REFERENCE = "3df4b6115c30e32d81e22fbe359d52af5cffb65965d6b8034474cc3cd597ed56"
NATIVE = "47cbcc985f2107c3bbf598e0c3922b49cd7591fc941d750bed0ad7b2eb657308"
HOST = "9b9db9415e10c889a2b2fce58daa0dfc080fdeebbfa36aadd1aa8589cca14703"
ARMS = ("R", "C")
HISTORY = {
    "short": {"R": "34ec42426dd1401758dd8befbf044f7d117e995087f63018937daa685ca7190e",
              "C": "79391cd881f26713e12f6c4407ef58b9c6f632dd9b7aa778553118c50c0a8a16"},
    "warm": {"R": "a54eabd27adb26839d686c74e5deccc2f33bc2b5ad70f2ddeb464c8e7b5b3751",
             "C": "9db1db91d487c9b410801b77da4289e2593bc347676e2c31f5d3195601fe29aa"},
}


def schedule(data):
    def case(task="screen", **changes):
        return dict(
            Inputs=dict(ligand_dms_full=str(data / demo.LIGAND), receptor_dms_full=str(data / demo.RECEPTOR)),
            Outputs=dict(dir="poses"), Hardware=dict(ncpu=1),
            Settings=dict(task=task, search_mode="free", decomp=True,
                          center_x=-4.5569, center_y=25.1376, center_z=-30.5847,
                          size_x=30, size_y=30, size_z=30),
            Advanced=dict(seed=9996, ff_minimize_steps=0, exhaustiveness=2,
                          mc_steps=1, opt_steps=1, refine_steps=1, num_pose=2,
                          tor_lib=False, randomize=True) | changes)

    wide = dict(rmsd_limit=0, energy_range=1e9)
    return dict(short=case(), warm=case(randomize=False), input=case("score"), starts=case("randomize"),
                wide=case(**wide), raw=case(**wide, opt_steps=0, refine_steps=0),
                local=case(**wide, refine_steps=0), refine8=case(refine_steps=8), mc8=case(mc_steps=8))


def fixed(db, xyz):
    """One exact decimal expansion per binary32 value, identical for both readers."""
    common = [struct.unpack("!fff", struct.pack("!fff", *point)) for point in xyz]
    flat = [v for point in common for v in point]
    if not flat or not all(map(math.isfinite, flat)):
        raise ValueError("invalid fixed coordinates")
    text = " ".join(format(Decimal.from_float(x), "f") for x in flat)
    db.touch(exist_ok=False)
    with closing(sqlite3.connect(db)) as con, con:
        con.execute("CREATE TABLE selected_poses (name TEXT, rank INTEGER, xyz TEXT)")
        con.execute("INSERT INTO selected_poses VALUES ('', 0, ?)", (text,))
    return common


def read(path, atoms, bonds, submitted=None):
    raw = path.read_bytes()
    if not raw.endswith(b"$$$$\n"):
        raise ValueError("truncated SDF")
    poses = []
    for index, mol in enumerate(Chem.ForwardSDMolSupplier(io.BytesIO(raw), sanitize=False, removeHs=False)):
        if mol is None or mol.GetNumConformers() != 1 or mol.GetProp("_Name") or index >= 2:
            raise ValueError("invalid or extra pose")
        edges = sorted((*sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx())), b.GetBondTypeAsDouble())
                       for b in mol.GetBonds())
        if (edges != bonds or [a.GetAtomicNum() for a in mol.GetAtoms()] != [a[0] for a in atoms]
                or any(a.GetFormalCharge() for a in mol.GetAtoms())):
            raise ValueError("changed atom order or ligand graph")
        props = mol.GetPropsAsDict(autoConvertStrings=False)
        if props.get("ud2_molecule_name") != "" or props.get("ud2_pose_index") != str(index):
            raise ValueError("changed ligand or rank")
        conf = mol.GetConformer()
        xyz = [tuple(conf.GetAtomPosition(i)) for i in range(len(atoms))]
        if not conf.Is3D() or not all(math.isfinite(c) for point in xyz for c in point):
            raise ValueError("invalid coordinates")
        drift = None
        if submitted is not None:
            drift = max(abs(a - b) for x, y in zip(xyz, submitted, strict=True)
                        for a, b in zip(x, y, strict=True))
            if index or drift > .0001:
                raise ValueError(f"fixed coordinate mismatch at rank {index}, max drift {drift}")
        fields = ("pose_score", "pose_inter", "pose_intra", "pose_penalty", "affinity_score",
                  "binding_free_energy")
        scores = {k: float(props["vina_" + k]) for k in fields}
        if (not all(map(math.isfinite, scores.values()))
                or scores["affinity_score"] != scores["binding_free_energy"]):
            raise ValueError("invalid score")
        total = math.fsum(scores[k] for k in ("pose_inter", "pose_intra", "pose_penalty"))
        sums = {}
        for term in ("inter_energy", *TERMS):
            values = list(map(float, props["atom_" + term].split()))
            if len(values) != len(atoms) or not all(map(math.isfinite, values)):
                raise ValueError(f"invalid atom decomposition for {term}")
            sums[term] = math.fsum(values)
        poses.append(dict(xyz=xyz, rank=index, max_drift=drift, atom_sums=sums,
                          balance_error=abs(total - scores["pose_score"]), **scores))
    if not poses or len(poses) != raw.splitlines().count(b"$$$$"):
        raise ValueError("incomplete or empty SDF")
    return poses


def bottleneck(left, right, atoms):
    if len(left) != len(right):
        return None
    heavy = [i for i, a in enumerate(atoms) if a[0] > 1]

    def rmsd(x, y):
        return math.sqrt(math.fsum(math.dist(x[i], y[i])**2 for i in heavy) / len(heavy))

    return min(max(rmsd(a, b) for a, b in zip(left, perm, strict=True)) for perm in permutations(right))


def compare(raw, matrix, *, valid):
    (rr, rc), (cr, cc) = matrix
    within = [rc - rr, cc - cr]
    between = [cr - rr, cc - rc]
    residual = [raw[0] - rr, raw[1] - cc]
    dominant = (valid and raw == [.510, 127.520] and min(within) >= .99 * 127.010
                and max(map(abs, between)) <= .01 and max(map(abs, residual)) <= .1)
    return dict(within=within, between=between, residual=residual, structure_dominates=dominant)


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")


def invoke(root, cmd, cfg, atoms, bonds, submitted):
    root.mkdir()
    request = root / "input.yaml"
    request.write_text(yaml.safe_dump(cfg, sort_keys=False))
    record = dict(command=cmd, yaml_sha256=demo.digest(request), exit=None, error=None)
    output = root / "poses" / "ligand_ejm42_enriched_1.sdf"
    try:
        with (root / "console.log").open("xb") as log:
            with subprocess.Popen(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT,
                                  start_new_session=True) as proc:
                try:
                    record["exit"] = proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    record["exit"] = proc.wait()
                    raise
        if record["exit"]:
            raise ValueError("nonzero CLI exit")
        if output.is_symlink() or not output.is_file() or list(output.parent.glob("*.sdf")) != [output]:
            raise ValueError("missing or unexpected SDF")
        record["sdf_sha256"] = demo.digest(output)
        record["poses"] = read(output, atoms, bonds, submitted)
    except (subprocess.TimeoutExpired, OSError, ValueError, KeyError) as exc:
        record["error"] = str(exc)
    record["console_sha256"] = demo.digest(root / "console.log")
    write(root / "receipt.json", record)
    return record


def inventory(reference, host, data):
    scripts = [host / "bin/ud2", *sorted((host / "ud2").glob("*.py"))]
    index = "".join(f"{demo.digest(p)}  {p.relative_to(host)}\n" for p in scripts)
    source = Path(__file__).resolve()
    plan = source.parents[1] / "docs/short-search-plan.md"
    identity = dict(plan=demo.digest(plan), reference=demo.digest(reference),
                    native=demo.digest(host / "libexec/dock"), host=sha256(index.encode()).hexdigest())
    if identity != dict(plan=PLAN, reference=REFERENCE, native=NATIVE, host=HOST):
        raise ValueError(f"unexpected program or plan identity {identity}")
    ligand = demo.check_inputs(data)
    return ligand, dict(**identity, inputs=demo.INPUTS, harness=demo.digest(source),
                        python=sys.version, rdkit=rdBase.rdkitVersion, yaml=yaml.__version__)


def run(reference, host, data, dest):
    (atoms, bonds), identity = inventory(reference, host, data)
    dest.mkdir()
    cells = schedule(data)
    write(dest / "schedule.json", dict(identity=identity, cells=cells))
    commands = {"R": [str(reference), "input.yaml"],
                "C": [sys.executable, "-I", "-B", "-X", f"pycache_prefix={dest / 'cache'}",
                      str(host / "bin/ud2"), "input.yaml"]}
    runs, problems = {}, []

    def pair(name, cfg, submitted=None):
        paths = {}
        for arm in ARMS:
            root = dest / f"{name}-{arm}"
            call = invoke(root, commands[arm], cfg, atoms, bonds, submitted)
            paths[arm] = call
            if call["error"]:
                problems.append([root.name, call["error"]])
            elif name in HISTORY and call["sdf_sha256"] != HISTORY[name][arm]:
                problems.append([root.name, "historical SDF mismatch"])
            for pose in call.get("poses", []):
                if pose["balance_error"] > .0021:
                    problems.append([root.name, pose["rank"], "pose term residual", pose["balance_error"]])
        runs[name] = paths

    existing = [row[1:] for row in atoms]
    for name, cfg in cells.items():
        pair(name, cfg, existing if name == "input" else None)
    # Keep every selected row separate, including poses duplicated across contrasts.
    sources = {"dms": existing}
    for cell in ("short", "warm", "wide"):
        for arm in ARMS:
            for pose in runs[cell][arm].get("poses", []):
                sources[f"{cell}-{arm}-{pose['rank']}"] = pose["xyz"]
    selected = {}
    for name, xyz in sources.items():
        db = dest / f"{name}.sqlite"
        common = fixed(db, xyz)
        selected[name] = dict(xyz=common, sqlite_sha256=demo.digest(db))
        cfg = cells["input"]
        pair("score-" + name, cfg | {"Inputs": cfg["Inputs"] | dict(selected_poses=str(db))}, common)
        if demo.digest(db) != selected[name]["sqlite_sha256"]:
            problems.append([name, "selected file changed"])

    matches = {}
    for cell in cells:
        coords = [[p["xyz"] for p in runs[cell][a].get("poses", [])] for a in ARMS]
        if all(coords):
            matches[cell] = bottleneck(*coords, atoms)
    if inventory(reference, host, data)[1] != identity:
        problems.append(["inventory changed"])
    primary = ["short", "score-short-R-0", "score-short-C-0"]
    comparison = None
    if all(runs.get(name, {}).get(a, {}).get("poses") for name in primary for a in ARMS):
        raw = [runs["short"][a]["poses"][0]["pose_score"] for a in ARMS]
        matrix = [[runs[name][a]["poses"][0]["pose_score"] for name in primary[1:]] for a in ARMS]
        comparison = compare(raw, matrix, valid=not problems)
    result = dict(identity=identity, runs=runs, selected=selected, anomalies=problems,
                  heavy_rmsd=matches, primary=comparison)
    write(dest / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("reference", "host", "data", "dest"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    if len(os.sched_getaffinity(0)) != 1 or os.environ.get("CUDA_VISIBLE_DEVICES") != "":
        parser.error("require a single pinned CPU and CUDA_VISIBLE_DEVICES=''")
    result = run(*(p.resolve() for p in (args.reference, args.host, args.data, args.dest)))
    print(json.dumps({k: result[k] for k in ("anomalies", "heavy_rmsd", "primary")}))
    if result["anomalies"] or not result["primary"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
