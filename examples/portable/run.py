"""Run a small synthetic search twice or verify the saved results offline."""
import argparse
from contextlib import closing
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys

from rdkit import Chem, rdBase
import yaml


# Reuse the package and untitled SDF checks. The TYK2 data are never opened.
CHECKER = Path(__file__).resolve().parents[1] / "tyk2/run.py"
helpers = runpy.run_path(str(CHECKER))
check_release = helpers["check_release"]
digest = helpers["digest"]
LIGAND = ((0., 0., 0.), (1.53, 0., 0.), (2.10, 1.42, 0.))
BONDS = [(0, 1, 1), (1, 2, 1)]
POCKET = ((-4.55, .2, .5), (4.4, -.2, .35), (.2, -4.5, -.3),
          (-.4, 4.3, .2), (.3, -.1, -4.25), (-.3, .2, 4.7))
SDF = "out/propane_1.sdf"
CONFIG = yaml.safe_dump(dict(
    Inputs=dict(ligand_dms_full="../data/propane.dms", receptor_dms_full="../data/pocket.dms"),
    Outputs=dict(dir="out"), Hardware=dict(ncpu=1),
    Settings=dict(task="screen", search_mode="free", decomp=True,
                  center_x=0, center_y=0, center_z=0, size_x=12, size_y=12, size_z=12),
    Advanced=dict(seed=12345, exhaustiveness=4, randomize=True, mc_steps=8, opt_steps=5,
                  refine_steps=8, num_pose=3, rescore_pool=4, energy_range=10, rmsd_limit=1)),
    sort_keys=False).encode()


def database(points, bonds):
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE particle(id INTEGER PRIMARY KEY, anum INTEGER, x REAL, y REAL, z REAL,
                                  charge REAL, resname TEXT, resid INTEGER, chain TEXT, name TEXT);
            CREATE TABLE ud2_atom_props(atom_id INTEGER PRIMARY KEY, vina_type INTEGER);
            CREATE TABLE bond(p0 INTEGER, p1 INTEGER, [order] INTEGER);
        """)
        for i, point in enumerate(points):
            db.execute("INSERT INTO particle VALUES (?,6,?,?,?,0,'SYN',?,'A','C')",
                       (i, *point, i + 1))
            db.execute("INSERT INTO ud2_atom_props VALUES (?,2)", (i,))
        db.executemany("INSERT INTO bond VALUES (?,?,?)", bonds)
        db.commit()
        return db.serialize()


def inputs():
    return {"data/propane.dms": database(LIGAND, BONDS), "data/pocket.dms": database(POCKET, [])}


def prepare(dest):
    (dest / "data").mkdir()
    for name, raw in inputs().items():
        (dest / name).write_bytes(raw)


def poses(path):
    rows = helpers["read_sdf"](path, [(6, *point) for point in LIGAND], BONDS)
    if any(a["pose_score"] > b["pose_score"] for a, b in zip(rows, rows[1:])):
        raise ValueError("poses are out of score order")
    mols = Chem.SDMolSupplier(str(path), removeHs=False)
    for mol, row in zip(mols, rows, strict=True):
        if mol is None or row["pose_inter"] == 0:
            raise ValueError("expected a ligand with a nonzero interaction")
        xyz = [tuple(mol.GetConformer().GetAtomPosition(i)) for i in range(3)]
        if any(abs(math.fsum(axis) / 3) > 6 for axis in zip(*xyz)):
            raise ValueError("pose center outside the box")
        # Each V2000 coordinate was rounded to the nearest 0.0001 angstrom.
        for i, j in combinations(range(3), 2):
            if abs(math.dist(xyz[i], xyz[j]) - math.dist(LIGAND[i], LIGAND[j])) > .000174:
                raise ValueError("rigid triangle changed")
    return rows


def receipt(dest, manifest, engine, *, sealed):
    expected = inputs()
    names = set(expected)
    for repeat in ("run-1", "run-2"):
        expected[repeat + "/input.yaml"] = CONFIG
        names.update(f"{repeat}/{f}" for f in ("input.yaml", "console.log", "ud.log", SDF))
    if sealed:
        names.add("receipt.json")
    found = set()
    for path in dest.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("linked or non-regular file in the example")
        if path.is_file():
            found.add(str(path.relative_to(dest)))
    if found != names:
        raise ValueError("missing or extra example files")
    if any((dest / k).read_bytes() != raw for k, raw in expected.items()):
        raise ValueError("generated input changed")
    files = {k: digest(dest / k) for k in names - {"receipt.json"}}
    for repeat in ("run-1", "run-2"):
        if (dest / repeat / "ud.log").read_text().splitlines() != ["CPU task screen", SDF]:
            raise ValueError("expected a CPU screen log")
    if files["run-1/" + SDF] != files["run-2/" + SDF]:
        raise ValueError("repeated SDFs differ")
    return dict(manifest=manifest, engine=engine, files=files, driver=digest(Path(__file__)),
                checker=digest(CHECKER), rdkit=rdBase.rdkitVersion, sqlite=sqlite3.sqlite_version,
                poses=poses(dest / "run-1" / SDF))


def encode(record):
    return (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(package, dest, pin):
    package = package.resolve(strict=True)
    if dest.resolve().is_relative_to(package):
        raise ValueError("choose a destination outside the package")
    engine = check_release(package, pin)
    dest.mkdir(mode=0o700)
    prepare(dest)
    for repeat in ("run-1", "run-2"):
        folder = dest / repeat
        folder.mkdir()
        (folder / "input.yaml").write_bytes(CONFIG)
        cmd = [sys.executable, "-I", "-B", "-X", f"pycache_prefix={folder.resolve() / 'cache'}",
               str(package / "bin/ud2"), "input.yaml"]
        with (folder / "console.log").open("xb") as log:
            subprocess.run(cmd, cwd=folder, check=True, timeout=120, stdout=log, stderr=subprocess.STDOUT)
        check_release(package, pin)
    raw = encode(receipt(dest, pin, engine, sealed=False))
    with (dest / "receipt.json").open("xb") as stream:
        stream.write(raw)
    return sha256(raw).hexdigest()


def verify(dest, pin):
    path = dest / "receipt.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular receipt")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise ValueError("wrong receipt digest")
    saved = json.loads(raw)
    current = receipt(dest, saved["manifest"], saved["engine"], sealed=True)
    if encode(current) != raw:
        raise ValueError("receipt and example disagree")
    return current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("run")
    start.add_argument("package", type=Path)
    start.add_argument("dest", type=Path)
    start.add_argument("--manifest-sha256", required=True)
    check = commands.add_parser("verify")
    check.add_argument("dest", type=Path)
    check.add_argument("receipt_sha256")
    args = parser.parse_args()
    try:
        if args.action == "run":
            print(run(args.package, args.dest, args.manifest_sha256))
        else:
            print(encode(verify(args.dest, args.receipt_sha256)).decode(), end="")
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
