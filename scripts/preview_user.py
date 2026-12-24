"""Check two ordinary single-ligand screen output directories offline."""
import argparse
from contextlib import closing
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
import sqlite3

from rdkit import Chem, rdBase


SCORES = ("pose_score", "affinity_score", "binding_free_energy", "intra_inter",
          "intra", "inter", "box_penalty", "torsion_number_energy")
COMPONENTS = ("pose_intra", "pose_inter", "pose_penalty")
LABELS = ("polar_env_raw", "arom_contact_raw", "torsion_strain_raw", "elec_neutral",
          "elec_charged", "polar_env_burial", "polar_env_hbond_sat", "n_class")
FF_SCORES = ("ff_total_energy", "ff_interaction_energy", "ff_intra_ligand_energy",
             "ud2_ff_torsion_offset", "ud2_ff_total_dms_torsion")
FF_ATOMS = ("atom_ff_total", "atom_ff_inter_lj", "atom_ff_inter_coulomb",
            "atom_ff_intra_lj", "atom_ff_intra_coulomb", "atom_ff_torsion", "atom_ff_bond", "atom_ff_angle")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def graph(raw):
    """Read one DMS graph in particle order from the pinned bytes."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(raw)
        db.execute("PRAGMA trusted_schema=OFF")
        tables = {t for t, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        require({"particle", "bond", "ud2_atom_props"} <= tables, "missing prepared ligand tables")
        elements = []
        for i, element, x, y, z, charge in db.execute("SELECT id,anum,x,y,z,charge FROM particle ORDER BY id"):
            require(type(i) is int and i == len(elements) and type(element) is int and 1 <= element <= 118
                    and all(type(v) in (float, int) and math.isfinite(v) for v in (x, y, z, charge)),
                    "invalid particle or coordinates")
            elements.append(element)
        n = len(elements)
        types = db.execute("SELECT atom_id,vina_type FROM ud2_atom_props ORDER BY atom_id").fetchall()
        require(n and len(types) == n, "incomplete atom table")
        for j, (i, kind) in enumerate(types):
            require(type(i) is int and i == j and type(kind) is int and 0 <= kind < 21
                    and (kind == 0) == (elements[i] == 1), "invalid atom index or Vina hydrogen label")
        if "ud2_molecules" in tables:
            rows = db.execute("SELECT molecule_id,atom_offset,natom FROM ud2_molecules").fetchall()
            require(len(rows) == 1 and all(type(x) is int for x in rows[0]) and rows[0][1:] == (0, n),
                    "expected a single complete molecule")
            owner = rows[0][0]
            for table in ("ud2_atom_props", "ud2_metadata", "ud2_formal_charges"):
                if table in tables:
                    require(all(type(i) is int and i == owner
                                for i, in db.execute(f"SELECT molecule_id FROM {table}")),
                            f"wrong owner in {table}")

        metadata = {}
        if "ud2_metadata" in tables:
            for key, value in db.execute("SELECT key,value FROM ud2_metadata"):
                if key in {"original_name", "molecule_name", "sdf_natom"}:
                    require(key not in metadata, "ambiguous ligand metadata")
                    metadata[key] = value
        title = metadata.get("original_name") or metadata.get("molecule_name") or ""
        require(isinstance(title, str) and str(metadata.get("sdf_natom", 0)) in ("0", str(n)),
                "expected a complete ligand in the SDF")
        charges = {}
        if "ud2_formal_charges" in tables:
            for i, q in db.execute("SELECT atom_id,formal_charge FROM ud2_formal_charges"):
                require(type(i) is int and 0 <= i < n and i not in charges and type(q) is int,
                        "invalid or repeated formal charge")
                charges[i] = q
        bonds = {}
        for i, j, order in db.execute("SELECT p0,p1,[order] FROM bond"):
            require(all(type(k) is int for k in (i, j, order)) and 0 <= i < n and 0 <= j < n and i != j
                    and order in (1, 2, 3, 4), "invalid or unsupported DMS bond")
            pair = min(i, j), max(i, j)
            require(pair not in bonds, "repeated bond")
            bonds[pair] = 1.5 if order == 4 else order
    heavy_types = [kind for _, kind in types if kind]
    return title, [(z, charges.get(i, 0)) for i, z in enumerate(elements)], bonds, heavy_types


def scalar(mol, key):
    require(mol.HasProp(key), f"missing {key}")
    value = mol.GetProp(key)
    require(re.fullmatch(r"-?[0-9]+\.[0-9]{3}", value) and math.isfinite(float(value)),
            f"invalid {key}")
    return float(value)


def heavy_sites(mol, types):
    """Check the ordered nonhydrogen rows written for every scored pose."""
    expected = {"ud2_heavy_" + k for k in ("type", "class", "apolar", "polar", "hbond")} if types else set()
    actual = {k for k in mol.GetPropNames() if k.startswith("ud2_heavy_")}
    require(actual == expected, "missing or unexpected ud2_heavy_ columns")
    if not types:
        require(scalar(mol, "ud2_n_class") == 0, "wrong ud2_n_class")
        return []
    require(mol.GetProp("ud2_heavy_type").split() == [f"{kind}.0000" for kind in types],
            "ud2_heavy_type differs from the ligand")
    classes = mol.GetProp("ud2_heavy_class").split()
    require(len(classes) == len(types) and set(classes) <= {"0.0000", "1.0000"}, "invalid ud2_heavy_class")
    require(classes.count("1.0000") == scalar(mol, "ud2_n_class"), "wrong ud2_n_class")
    for key in ("ud2_heavy_apolar", "ud2_heavy_polar", "ud2_heavy_hbond"):
        row = mol.GetProp(key).split()
        require(len(row) == len(types) and
                all(re.fullmatch(r"[0-9]+\.[0-9]{4}", x) and math.isfinite(float(x)) for x in row),
                f"invalid {key}")
    return classes


def forcefield(mol, decomp):
    # The writer also emits static energies when ff_minimize_steps is zero.
    tags = {k for k in mol.GetPropNames()
            if k.startswith(("ff_", "ud2_ff_", "atom_ff_", "opt_ff_", "decomp_unwritten_ff_"))}
    if not tags:
        return {}
    require(not any(k.startswith(("opt_ff_", "ff_minimize_")) for k in tags),
            "force-field minimization is outside this check")
    expected = FF_SCORES + (FF_ATOMS if decomp else ())
    require(tags == set(expected), "incomplete or unexpected force-field fields")
    values = {k: scalar(mol, k) for k in FF_SCORES}
    total, inter, intra, offset, dms = values.values()
    # The displayed intra includes the constant torsion offset. Account for
    # all five spacings because either total can have substantial cancellation.
    tolerance = .0015 + 4 * sum(map(math.ulp, values.values()))
    require(abs(total - (inter + intra)) <= tolerance and abs(total - (dms + offset)) <= tolerance,
            "inconsistent force-field energies")
    if decomp:
        columns = []
        for key in FF_ATOMS:
            items = mol.GetProp(key).split()
            require(len(items) == mol.GetNumAtoms() and
                    all(re.fullmatch(r"-?[0-9]+\.[0-9]{4}", x) and math.isfinite(float(x)) for x in items),
                    f"invalid {key}")
            columns.append(list(map(float, items)))
        for row in zip(*columns, strict=True):
            require(abs(row[0] - math.fsum(row[1:])) <= .0004 + 4 * sum(map(math.ulp, row)),
                    "inconsistent per-atom force-field terms")
        # Preserve the writer's pre-serialization tolerance, then allow for
        # the rounded total and every independently rounded atom entry.
        tolerance = .0005 + .00005 * mol.GetNumAtoms() + max(1.e-7, 1.e-10 * abs(total))
        require(abs(total - math.fsum(columns[0])) <= tolerance, "inconsistent force-field decomposition")
    return values


def scores(mol, decomp):
    for label in LABELS:
        scalar(mol, "ud2_" + label)
    if mol.HasProp("ud2_ring_bias_raw"):
        scalar(mol, "ud2_ring_bias_raw")
    require(scalar(mol, "ud2_n_heavy") == mol.GetNumHeavyAtoms(), "wrong heavy atom count")
    fields = SCORES + (COMPONENTS if decomp else ())
    values = {k: scalar(mol, "vina_" + k) for k in fields}
    require(values["binding_free_energy"] == values["affinity_score"], "inconsistent affinity")
    totals = [("intra_inter", ("intra", "inter", "box_penalty"))]
    if decomp:
        totals.append(("pose_score", COMPONENTS))
    for total, components in totals:
        # Four scores rounded to 0.001 and room for the binary64 additions and readback.
        parts = [values[k] for k in components]
        tolerance = .002 + 4 * sum(math.ulp(x) for x in parts + [values[total]])
        require(abs(math.fsum(parts) - values[total]) <= tolerance, f"inconsistent {total}")
    return values


def poses(raw, ligand, limit):
    title, atoms, bonds, heavy_types = ligand
    # RDKit collapses repeated SD properties. Check framing and duplicates
    # on each original record before relying on its parsed properties.
    records = re.split(rb"(?m)^\$\$\$\$\n", raw)
    require(records.pop() == b"" and 1 <= len(records) <= limit, "truncated SDF or invalid pose count")
    rows = []
    with Chem.ForwardSDMolSupplier(io.BytesIO(raw), strictParsing=True, sanitize=False, removeHs=False) as reader:
        for i, (mol, record) in enumerate(zip(reader, records, strict=True)):
            tags = re.findall(rb"(?m)^>[^\n<>]*<([^>\n]+)>", record)
            require(len(tags) == len(set(tags)) and b"_Name" not in tags, "ambiguous SDF properties")
            require(mol is not None and mol.GetNumConformers() == 1, f"unreadable pose {i}")
            require(mol.GetProp("_Name") == title and mol.HasProp("ud2_molecule_name")
                    and mol.GetProp("ud2_molecule_name") == title and mol.HasProp("ud2_pose_index")
                    and mol.GetProp("ud2_pose_index") == str(i), f"wrong ligand or pose index at {i}")
            require([(a.GetAtomicNum(), a.GetFormalCharge()) for a in mol.GetAtoms()] == atoms
                    and not any(a.GetIsotope() or a.HasQuery() for a in mol.GetAtoms()),
                    f"changed atom order, element or charge at {i}")
            edges = {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx()))): b.GetBondTypeAsDouble()
                     for b in mol.GetBonds()}
            require(mol.GetNumBonds() == len(bonds) and edges == bonds, f"changed bonds at {i}")
            conf = mol.GetConformer()
            require(conf.Is3D() and all(math.isfinite(x) for j in range(len(atoms))
                                        for x in conf.GetAtomPosition(j)), f"invalid 3D pose {i}")
            require(not mol.HasProp("ud2_bias_energy"), "expected an unbiased screen")
            classes = heavy_sites(mol, heavy_types)
            if i == 0:
                decomp = bool(mol.HasProp("vina_pose_intra"))
                initial_classes = classes
            else:
                require(classes == initial_classes, "ud2_heavy_class changed between poses")
            require(all(bool(mol.HasProp("vina_" + k)) == decomp for k in COMPONENTS),
                    "partial or inconsistent decomposition")
            values = scores(mol, decomp)
            values.update(forcefield(mol, decomp))
            require(not rows or rows[0].get("ud2_ff_torsion_offset") == values.get("ud2_ff_torsion_offset"),
                    "force-field availability or torsion offset changed between poses")
            require(not rows or rows[-1]["pose_score"] <= values["pose_score"], "poses out of score order")
            rows.append(dict(index=i, **values))
    return rows


def check(ligand, first, second, *, ligand_sha256, num_pose):
    require(type(num_pose) is int and num_pose > 0, "expected a positive num_pose limit")
    require(not ligand.is_symlink() and ligand.is_file(), "expected a regular DMS file")
    data = ligand.read_bytes()
    require(sha256(data).hexdigest() == ligand_sha256, "wrong ligand digest")
    identity = graph(data)
    name = ligand.stem + "_1.sdf"
    for folder in (first, second):
        require(not folder.is_symlink() and folder.is_dir() and list(folder.iterdir()) == [folder / name],
                "expected only the matching SDF in each output directory")
        path = folder / name
        require(not path.is_symlink() and path.is_file(), "expected a regular SDF")
    left, right = first / name, second / name
    require(not left.samefile(right), "both outputs refer to the same file")
    raw = left.read_bytes()
    require(raw == right.read_bytes(), "repeated output bytes differ")
    rows = poses(raw, identity, num_pose)
    return dict(schema="preview-user-v1", ligand_sha256=ligand_sha256, sdf_sha256=sha256(raw).hexdigest(),
                rdkit=rdBase.rdkitVersion, num_pose=num_pose, count=len(rows), poses=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ligand", "first", "second"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--ligand-sha256", required=True)
    parser.add_argument("--num-pose", type=int, required=True)
    try:
        print(json.dumps(check(**vars(parser.parse_args())), sort_keys=True, allow_nan=False))
    except (OSError, ValueError, OverflowError, sqlite3.Error) as exc:
        parser.error(str(exc))
