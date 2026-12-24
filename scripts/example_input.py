"""Prepare or replay a single rigid, explicit-hydrogen Vina input. Never run dock."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from rdkit import Chem, rdBase
from rdkit.Chem.rdPartialCharges import ComputeGasteigerCharges
import yaml

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import prepare as database, run
from scripts.preview_real_reader import regular
from scripts.preview_user import require
from ud2 import cli, dms, protocol, runner


def ligand_sdf(raw):
    require(raw.splitlines().count(b"$$$$") == 1 and raw.rstrip().endswith(b"$$$$"),
            "expected exactly one terminated ligand SDF record")
    molecules = list(Chem.ForwardSDMolSupplier(io.BytesIO(raw), removeHs=False))
    require(len(molecules) == 1 and molecules[0] is not None, "invalid ligand")
    mol = molecules[0]
    title = raw.splitlines()[0].decode("utf-8")
    require(mol.GetProp("_Name") == title and (not title or title.isprintable()),
            "ambiguous SDF title")
    validate(mol, {1, 6, 8})
    require(mol.GetNumAtoms() <= 999 and mol.GetNumBonds() <= 999, "outside V2000 limits")
    # Exclude every non-ring single axis with a heavy substituent on each side.
    for bond in mol.GetBonds():
        if bond.GetBondType() == Chem.BondType.SINGLE and not bond.IsInRing():
            ends = bond.GetBeginAtom(), bond.GetEndAtom()
            require(any(len(heavy(a)) <= 1 for a in ends), "unsupported flexible ligand")
    ComputeGasteigerCharges(mol, throwOnParamFailure=True)
    return mol


def conect_orders(rows):
    """Count targets within one direction. A reciprocal row confirms that count."""
    orders = {}
    seen = set()
    for line in rows:
        if not line.startswith("CONECT"):
            continue
        fields = [line[i:i+5].strip() for i in range(6, len(line.rstrip()), 5)]
        require(len(fields) >= 2 and all(s.isdigit() for s in fields), "invalid CONECT row")
        source, *targets = map(int, fields)
        for target, count in Counter(targets).items():
            require(source != target and count <= 3 and (source, target) not in seen,
                    "invalid or repeated CONECT direction")
            seen.add((source, target))
            edge = min(source, target), max(source, target)
            require(orders.setdefault(edge, count) == count, "conflicting CONECT bond orders")
    require(orders, "missing CONECT graph")
    return orders


def receptor_pdb(raw):
    text = raw.decode("ascii")
    rows = text.splitlines()
    require(not any(line.startswith(("MODEL ", "ENDMDL")) for line in rows),
            "expected one unambiguous PDB without MODEL blocks")
    atoms = [line for line in rows if line.startswith(("ATOM  ", "HETATM"))]
    require(atoms and all(row[16:17] == " " and row[76:78].strip() for row in atoms),
            "require explicit elements and no alternate locations")
    serials = [int(row[6:11]) for row in atoms]
    require(len(set(serials)) == len(atoms), "duplicate PDB serial")
    expected = conect_orders(rows)
    mol = Chem.MolFromPDBBlock(text, removeHs=False, proximityBonding=False, sanitize=False)
    require(mol is not None and mol.GetNumAtoms() == len(atoms), "incomplete receptor")
    for atom, serial, row in zip(mol.GetAtoms(), serials, atoms, strict=True):
        require(atom.GetPDBResidueInfo().GetSerialNumber() == serial
                and atom.GetSymbol().upper() == row[76:78].strip().upper(),
                "changed PDB atom identity")
    actual = {}
    for bond in mol.GetBonds():
        i, j = serials[bond.GetBeginAtomIdx()], serials[bond.GetEndAtomIdx()]
        require(bond.GetBondType() in (Chem.BondType.SINGLE, Chem.BondType.DOUBLE, Chem.BondType.TRIPLE),
                "unsupported CONECT bond")
        actual[min(i, j), max(i, j)] = bond.GetBondTypeAsDouble()
    require(expected == actual, "CONECT and parsed receptor bond orders differ")
    # Validate chemistry on a copy so aromatic perception cannot reassign
    # the supplied alternating single/double bonds before writing the DMS.
    checked = Chem.Mol(mol)
    Chem.SanitizeMol(checked)
    validate(checked, {1, 6, 7, 8})
    return mol


def validate(mol, elements):
    types = (Chem.BondType.SINGLE, Chem.BondType.DOUBLE, Chem.BondType.TRIPLE, Chem.BondType.AROMATIC)
    require(all(not b.HasQuery() and b.GetBondType() in types for b in mol.GetBonds()), "unsupported bond")
    require(mol.GetNumConformers() == 1 and mol.GetConformer().Is3D()
            and len(Chem.GetMolFrags(mol)) == 1, "expected one connected 3D structure")
    positions = list(map(tuple, mol.GetConformer().GetPositions()))
    require(len(set(positions)) == len(positions)
            and all(math.isfinite(v) for point in positions for v in point),
            "coincident or nonfinite coordinates")
    require(any(a.GetAtomicNum() == 1 for a in mol.GetAtoms()) and mol.GetNumHeavyAtoms() >= 2,
            "require explicit hydrogen atoms and two or more heavy atoms")
    for atom in mol.GetAtoms():
        require(atom.GetAtomicNum() in elements and not atom.HasQuery()
                and not (atom.GetIsotope() or atom.GetFormalCharge() or atom.GetNumRadicalElectrons()
                         or atom.GetNumImplicitHs() or atom.GetNumExplicitHs()),
                f"unsupported element, charge or valence at atom {atom.GetIdx()}")
    kekule = Chem.Mol(mol)
    Chem.Kekulize(kekule)
    valence = {1: 1, 6: 4, 7: 3, 8: 2}
    for atom in kekule.GetAtoms():
        require(sum(b.GetBondTypeAsDouble() for b in atom.GetBonds()) == valence[atom.GetAtomicNum()],
                f"incomplete neutral valence at atom {atom.GetIdx()}")


def heavy(atom):
    return [a for a in atom.GetNeighbors() if a.GetAtomicNum() != 1]


def kind(atom):
    """Common CHO subset and the receptor Vina-only nitrogen rule at bd2c5a87."""
    z = atom.GetAtomicNum()
    if z == 1:
        return 0
    neighbors = heavy(atom)
    if z == 6:
        return 3 if any(a.GetAtomicNum() != 6 for a in neighbors) else 2
    hydrogen = atom.GetDegree() > len(neighbors)
    if z == 8:
        return 11 if hydrogen else 10
    require(z == 7, "unsupported atom")
    if not hydrogen:
        return 6 if len(neighbors) <= 2 else 4
    amine = atom.GetDegree() == 3 and all(a.GetAtomicNum() == 6 and a.GetDegree() == 4
                                         for a in neighbors)
    return 7 if amine else 5


def write_dms(path, mol, *, receptor):
    """Build single-molecule tables and reuse the benchmark particle/type join."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE particle(id INTEGER PRIMARY KEY, anum INTEGER, x REAL, y REAL, "
                   "z REAL, charge REAL, resname TEXT, resid INTEGER, chain TEXT, name TEXT)")
        db.execute("CREATE TABLE bond(p0 INTEGER, p1 INTEGER, [order] INTEGER)")
        if not receptor:
            db.execute("CREATE TABLE ud2_metadata(key TEXT, value TEXT)")
            db.execute("INSERT INTO ud2_metadata VALUES ('original_name', ?)", (mol.GetProp("_Name"),))
            db.execute("CREATE TABLE ud2_root_atoms(atom_id INTEGER)")
            db.execute("CREATE TABLE ud2_atom_aromatic(atom_id INTEGER)")
        types = []
        for i, atom in enumerate(mol.GetAtoms()):
            point = tuple(mol.GetConformer().GetAtomPosition(i))
            if receptor:
                p = atom.GetPDBResidueInfo()
                residue = p.GetResidueName().strip(), p.GetResidueNumber(), p.GetChainId().strip(), p.GetName().strip()
                charge = 0.
            else:
                residue = "LIG", 1, "", atom.GetSymbol()
                charge = atom.GetDoubleProp("_GasteigerCharge")
                db.execute("INSERT INTO ud2_root_atoms VALUES (?)", (i,))
                if atom.GetIsAromatic():
                    db.execute("INSERT INTO ud2_atom_aromatic VALUES (?)", (i,))
            db.execute("INSERT INTO particle VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (i, atom.GetAtomicNum(), *point, charge, *residue))
            types.append((*point, kind(atom), 0, charge))
        kekule = mol
        if not receptor:
            kekule = Chem.Mol(mol)
            Chem.Kekulize(kekule)
        db.executemany("INSERT INTO bond VALUES (?,?,?)",
                       ((b.GetBeginAtomIdx(), b.GetEndAtomIdx(), int(b.GetBondTypeAsDouble()))
                        for b in kekule.GetBonds()))
        db.commit()
        return database.receptor_db(db.serialize(), types, path)


def prepare(ligand, receptor, root, center):
    raw_ligand, raw_receptor = regular(ligand), regular(receptor)
    lig, rec = ligand_sdf(raw_ligand), receptor_pdb(raw_receptor)
    require(len(center) == 3 and all(math.isfinite(x) for x in center), "invalid center")
    grid = {f"center_{a}": float(x) for a, x in zip("xyz", center, strict=True)}
    grid.update(size_x=20., size_y=20., size_z=20.)
    require(any(a.GetAtomicNum() > 1 and
                all(abs(x-c) <= 10 for x, c in zip(rec.GetConformer().GetAtomPosition(a.GetIdx()), center))
                for a in rec.GetAtoms()), "no receptor heavy atom inside the search box")
    config = yaml.safe_dump(run.config(Path("data"), 1234567, grid=grid), sort_keys=False).encode()
    cfg = cli.resolve(yaml.load(config, Loader=cli._ConfigLoader))
    root.mkdir(mode=0o700)
    (root/"data").mkdir(mode=0o700)
    paths = {"data/ligand.dms": write_dms(root/cfg.ligand, lig, receptor=False),
             "data/receptor.dms": write_dms(root/cfg.receptor, rec, receptor=True)}
    inputs = dms.load(root/cfg.ligand)
    target, = dms.load(root/cfg.receptor, receptor=True)
    indices, local, threads = next(runner.chunks([0], inputs, cfg))
    request = io.StringIO()
    cfg.header(request, indices, inputs, local, threads)
    protocol.write_batch(request, cfg.grid, target, inputs, cfg.angular)
    for name, content in (("input.yaml", config), ("request.txt", request.getvalue().encode())):
        (root/name).write_bytes(content)
        paths[name] = sha256(content).hexdigest()
    manifest = dict(schema="example-input-v1", qualified=False, center=list(map(float, center)),
                    ligand=sha256(raw_ligand).hexdigest(), receptor=sha256(raw_receptor).hexdigest(),
                    rdkit=rdBase.rdkitVersion, sqlite=sqlite3.sqlite_version, yaml=yaml.__version__, files=paths)
    raw = (json.dumps(manifest, sort_keys=True, allow_nan=False) + "\n").encode()
    (root/"manifest.json").write_bytes(raw)
    return sha256(raw).hexdigest()


def check(ligand, receptor, root, center, pin):
    with TemporaryDirectory() as tmp:
        expected = Path(tmp)/"case"
        require(prepare(ligand, receptor, expected, center) == pin, "source or preparation differs")
        require(not root.is_symlink() and {p.relative_to(root) for p in root.rglob("*")} ==
                {p.relative_to(expected) for p in expected.rglob("*")}, "unexpected case inventory")
        for path in expected.rglob("*"):
            actual = root/path.relative_to(expected)
            require(not actual.is_symlink() and (actual.is_dir() if path.is_dir()
                    else regular(actual) == path.read_bytes()), "changed case file")
    return json.loads(regular(root/"manifest.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for name in ("prepare", "check"):
        cmd = sub.add_parser(name)
        cmd.add_argument("ligand", type=Path)
        cmd.add_argument("receptor", type=Path)
        cmd.add_argument("root", type=Path)
        cmd.add_argument("--center", required=True, nargs=3, type=float)
        if name == "check":
            cmd.add_argument("--sha256", dest="pin", required=True)
    args = vars(parser.parse_args())
    try:
        if "pin" in args:
            print(json.dumps(check(**args), sort_keys=True, allow_nan=False))
        else:
            print(prepare(**args))
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    os.umask(0o077)
    main()
