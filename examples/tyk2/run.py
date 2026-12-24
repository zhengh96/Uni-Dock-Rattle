"""Two short TYK2 searches with an independently pinned Rattle package."""
import argparse
from contextlib import closing
from hashlib import file_digest, sha256
import io
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from rdkit import Chem, rdBase
import yaml


LIGAND = "ligand_ejm42_enriched.dms"
RECEPTOR = "receptor_enriched.dms"
INPUTS = {
    LIGAND: "0e26f107538fa58980f4e34e4c5c5f548d8765d51c57536c5e928712d9e9f153",
    RECEPTOR: "c5833e9c3c19c22505c36c933b500a388a1872a00731fa9f176da734a6a0c7ee",
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check_release(root, pin):
    index = root / "manifest.json"
    if index.is_symlink() or not index.is_file():
        raise ValueError("expected a regular release manifest")
    raw = index.read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise ValueError("release manifest differs from the trusted SHA-256")
    manifest = json.loads(raw)
    required = {"bin/ud2", "libexec/dock", "ud2/cli.py", "ud2/__init__.py", "ud2/runner.py"}
    if manifest["build"] != "rattle" or not required <= manifest["sha256"].keys():
        raise ValueError("expected a complete native Rattle package")
    files = {}
    for path in root.rglob("*"):
        name = path.relative_to(root)
        if path.is_symlink():
            raise ValueError(f"linked release artifact {name}")
        if path.is_dir() or str(name) == "manifest.json":
            continue
        if not path.is_file():
            raise ValueError(f"non-regular release artifact {name}")
        if path.parent.name == "__pycache__" and path.suffix == ".pyc":
            continue
        files[str(name)] = digest(path)
    if files != manifest["sha256"] or not all(os.access(root / p, os.X_OK) for p in ("bin/ud2", "libexec/dock")):
        raise ValueError("changed or incomplete release")
    return files["libexec/dock"]


def check_inputs(data):
    for name, expected in INPUTS.items():
        path = data / name
        if path.is_symlink() or not path.is_file() or digest(path) != expected:
            raise ValueError(f"wrong TYK2 input {name}")
    # Read the pinned single-ligand database without using the engine's parser.
    uri = (data / LIGAND).as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        atoms = db.execute("SELECT anum,x,y,z FROM particle ORDER BY id").fetchall()
        bonds = db.execute("SELECT min(p0,p1),max(p0,p1),[order] FROM bond ORDER BY 1,2").fetchall()
    return atoms, bonds


def config(data):
    return dict(
        Inputs=dict(ligand_dms_full=str(data / LIGAND), receptor_dms_full=str(data / RECEPTOR)),
        Outputs=dict(dir="out"), Hardware=dict(ncpu=1),
        Settings=dict(task="screen", search_mode="free", decomp=True, angular_hbond=True,
                      center_x=-4.557, center_y=25.138, center_z=-30.585,
                      size_x=22, size_y=22, size_z=22),
        Advanced=dict(seed=12345, exhaustiveness=4, randomize=True, mc_steps=8, opt_steps=5,
                      refine_steps=8, num_pose=3, rescore_pool=5, energy_range=10, rmsd_limit=1,
                      tor_lib=True))


def search(package, cfg, folder):
    folder.mkdir()
    (folder / "input.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    # Use the active interpreter, ignoring the checkout and previous bytecode.
    command = [sys.executable, "-I", "-B", "-X", f"pycache_prefix={folder / 'cache'}",
               str(package / "bin/ud2"), "input.yaml"]
    with (folder / "console.log").open("xb") as log:
        subprocess.run(command, cwd=folder, check=True, timeout=120,
                       stdout=log, stderr=subprocess.STDOUT)
    path = folder / "out" / "ligand_ejm42_enriched_1.sdf"
    if path.is_symlink() or not path.is_file() or list(path.parent.glob("*.sdf")) != [path]:
        raise ValueError("expected one new TYK2 SDF")
    return path


def read_sdf(path, atoms, bonds):
    raw = path.read_bytes()
    if not raw.endswith(b"$$$$\n"):
        raise ValueError("empty or truncated SDF")
    poses = []
    fields = ("pose_score", "affinity_score", "binding_free_energy", "pose_inter",
              "pose_intra", "pose_penalty")
    # The upstream fixture has no ligand title. Check the ordered graph instead.
    for index, mol in enumerate(Chem.ForwardSDMolSupplier(io.BytesIO(raw), removeHs=False, sanitize=False)):
        if mol is None or index >= 3 or mol.GetProp("_Name") or mol.GetNumConformers() != 1:
            raise ValueError("invalid TYK2 pose")
        edges = sorted((*sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx())), b.GetBondTypeAsDouble())
                       for b in mol.GetBonds())
        if (edges != bonds or [a.GetAtomicNum() for a in mol.GetAtoms()] != [a[0] for a in atoms]
                or any(a.GetFormalCharge() for a in mol.GetAtoms())):
            raise ValueError("changed ligand graph or atom order")
        props = mol.GetPropsAsDict(autoConvertStrings=False)
        if props.get("ud2_pose_index") != str(index) or props.get("ud2_molecule_name") != "":
            raise ValueError("wrong pose index or ligand identity")
        scores = {key: float(props.get("vina_" + key, "nan")) for key in fields}
        total = math.fsum(scores[k] for k in ("pose_inter", "pose_intra", "pose_penalty"))
        # Three independently rounded components and one rounded sum, each to 0.001.
        if (not all(map(math.isfinite, scores.values())) or abs(total - scores["pose_score"]) > .002000001
                or scores["affinity_score"] != scores["binding_free_energy"]):
            raise ValueError("missing or inconsistent score")
        conf = mol.GetConformer()
        xyz = [tuple(conf.GetAtomPosition(i)) for i in range(len(atoms))]
        if not conf.Is3D() or not all(math.isfinite(v) for point in xyz for v in point):
            raise ValueError("invalid coordinates")
        shifts = [math.dist(point, origin)**2 for point, (element, *origin) in zip(xyz, atoms)
                  if element > 1]
        rmsd = math.sqrt(math.fsum(shifts) / len(shifts))
        if rmsd <= .0001:
            raise ValueError("search returned unchanged input coordinates")
        poses.append(dict(index=index, input_heavy_rmsd=rmsd, **scores))
    if not poses or len(poses) != raw.splitlines().count(b"$$$$"):
        raise ValueError("invalid SDF record count")
    return poses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    package, data, dest = map(Path.resolve, (args.package, args.data, args.dest))
    engine = check_release(package, args.manifest_sha256)
    ligand = check_inputs(data)
    dest.mkdir()
    cfg = config(data)
    for repeat in (1, 2):
        path = search(package, cfg, dest / f"run-{repeat}")
        poses = read_sdf(path, *ligand)
        check_release(package, args.manifest_sha256)
        check_inputs(data)
        if repeat == 1:
            first_path = path
            first = digest(path)
    if digest(first_path) != first or digest(path) != first:
        raise ValueError("the two SDF files differ or were changed")
    report = dict(manifest=args.manifest_sha256, engine=engine, inputs=INPUTS, sdf=first,
                  rdkit=rdBase.rdkitVersion, poses=poses)
    with (dest / "summary.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Two identical SDFs, {len(poses)} pose(s) each. See {dest / 'summary.json'}")


if __name__ == "__main__":
    main()
