"""Read the single- and multi-molecule SQLite DMS layouts. Indices returned are local."""

from contextlib import closing
from dataclasses import dataclass, field
import math
from pathlib import Path
import sqlite3
import warnings


class InconsistentTypes(UserWarning):
    """Explicit legacy Vina hydrogen labels conflict with the particle elements."""


@dataclass(slots=True)
class Atom:
    element: int
    xyz: tuple[float, float, float]
    charge: float
    kind: int
    formal: int = 0
    aromatic: bool = False
    residue: tuple[str, int, str] | None = None
    name: str = ""


@dataclass(slots=True)
class Torsion:
    atoms: tuple[int, int, int, int]
    start: float
    mobile: tuple[int, ...]
    ranges: list[tuple[float, float]] = field(default_factory=list)


@dataclass(slots=True)
class Molecule:
    key: int
    offset: int
    size: int
    name: str
    atoms: list[Atom] = field(default_factory=list)
    bonds: list[tuple[int, int, int]] = field(default_factory=list)
    roots: list[int] = field(default_factory=list)
    torsions: dict[int, Torsion] = field(default_factory=dict)
    exclusions: set[tuple[int, int]] = field(default_factory=set)
    penalties: list[tuple[int, int, int, int, int, float, float]] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)
    properties: list[tuple[str, str]] = field(default_factory=list)
    stereo: dict[tuple[int, int], int] = field(default_factory=dict)
    anchors: list[tuple[int, float, float, float, float, float]] = field(default_factory=list)
    rings: list[tuple[tuple[int, ...], tuple[float, ...]]] = field(default_factory=list)
    merged: bool = False

    def local(self, atom):
        if type(atom) is not int or not self.offset <= atom < self.offset + self.size:
            raise ValueError(f"atom {atom} outside molecule {self.key}")
        return atom - self.offset


def finite(*values):
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in values):
        raise ValueError(f"invalid numeric data {values}")


def ring_carbon(residue, name):
    if len(residue) == 4 and residue[0] in "NC":
        residue = residue[1:]
    if residue == "TRP":
        return name in ("CG", "CD2", "CE3", "CZ2", "CZ3", "CH2")
    if residue in ("PHE", "TYR"):
        return name in ("CG", "CD1", "CD2", "CE1", "CE2") or (residue == "PHE" and name == "CZ")
    return False


def boundaries(db, tables, receptor):
    count = db.execute("SELECT count(*) FROM particle").fetchone()[0]
    if "ud2_molecules" in tables:
        if receptor:
            raise ValueError("receptor must be a single molecule")
        rows = db.execute("SELECT molecule_id, atom_offset, natom FROM ud2_molecules "
                          "ORDER BY atom_offset")
    else:
        rows = [(0, 0, count)]
    molecules = {}
    owner = []
    for key, offset, size in rows:
        if (not all(type(x) is int for x in (key, offset, size)) or size <= 0 or key in molecules
                or offset != len(owner) or offset + size > count):
            raise ValueError("invalid molecule boundaries")
        mol = molecules[key] = Molecule(key, offset, size, "", merged="ud2_molecules" in tables)
        owner.extend([mol] * size)
    if not owner or len(owner) != count:
        raise ValueError("incomplete molecule boundaries")
    return molecules, owner


def read_rows(db, path, receptor, use_ranges, strict):
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required = {"particle", "bond", "ud2_atom_props"}
    if required - tables:
        raise ValueError(f"missing tables {sorted(required - tables)}")
    molecules, owner = boundaries(db, tables, receptor)
    merged = "ud2_molecules" in tables
    key_col = "molecule_id" if merged else "0"
    extra = ",p.resname,p.resid,p.chain,p.name" if receptor else ""
    key_expr = "a.molecule_id" if merged else "0"
    sql = (f"SELECT p.id,p.anum,p.x,p.y,p.z,p.charge,a.vina_type,{key_expr}{extra} FROM particle p "
           "JOIN ud2_atom_props a ON p.id=a.atom_id ORDER BY p.id")
    count = 0
    mismatched = []
    for i, element, x, y, z, q, kind, key, *res in db.execute(sql):
        if type(i) is not int or i != count or i >= len(owner) or key != owner[i].key:
            raise ValueError("incomplete or misaligned atom table")
        if (type(kind) is not int or not 0 <= kind < 21 or type(element) is not int
                or not 1 <= element <= 118):
            raise ValueError(f"invalid Vina type or atomic number at atom {i}")
        if (kind == 0) != (element == 1):
            mismatched.append(i)
        finite(x, y, z, q)
        atom = Atom(element, (x, y, z), q, kind)
        if receptor:
            rn, rid, chain, atom_name = res
            atom.residue = (rn or "", rid, chain or "")
            atom.name = atom_name or ""
            atom.aromatic = kind == 2 and ring_carbon(rn or "", atom.name)
        owner[i].atoms.append(atom)
        count += 1
    if count != len(owner) or db.execute("SELECT count(*) FROM ud2_atom_props").fetchone()[0] != count:
        raise ValueError("incorrect atom count")
    if mismatched:
        error = (f"{path.name}: {len(mismatched)}/{count} hydrogen labels conflict with particle "
                 f"elements, first affected atom {mismatched[0]}")
        if strict:
            raise ValueError(error)
        warnings.warn(error + ". Preserving explicit Vina types for compatibility only. "
                      "Exclude this input from scientific evaluation.", InconsistentTypes, stacklevel=3)

    def by_atom(i):
        if type(i) is not int or i < 0 or i >= len(owner):
            raise ValueError(f"invalid atom {i}")
        return owner[i]

    def rows(table, columns, order=""):
        if table not in tables:
            return ()
        return db.execute(f"SELECT {columns} FROM {table} {order}")

    def keyed(table, columns, order=""):
        for key, *record in rows(table, f"{key_col},{columns}", order):
            if key not in molecules:
                raise ValueError(f"unknown molecule {key} in {table}")
            yield molecules[key], record

    for a, b, order in rows("bond", "p0,p1,[order]"):
        mol = by_atom(a)
        if a == b or type(order) is not int:
            raise ValueError("invalid bond")
        mol.bonds.append((mol.local(a), mol.local(b), order))
    if receptor:
        return list(molecules.values())
    for idx, *p in rows("ud2_bias", "atom_id,ref_x,ref_y,ref_z,v_set,r", "ORDER BY rowid"):
        finite(*p)
        mol = by_atom(idx)
        mol.anchors.append((mol.local(idx), *p))
    if ("ud2_ring_bias" in tables) != ("ud2_ring_bias_atoms" in tables):
        raise ValueError("incomplete ring bias tables")
    rings = {}
    for key, *values in rows("ud2_ring_bias", "ring_row,cx,cy,cz,nx,ny,nz,v_set", "ORDER BY ring_row"):
        finite(*values)
        if type(key) is not int or key in rings or math.hypot(*values[3:6]) < 1e-6:
            raise ValueError("invalid ring identifier or template normal")
        rings[key] = (tuple(values), {})
    for key, pos, atom in rows("ud2_ring_bias_atoms", "ring_row,pos,atom_id", "ORDER BY ring_row,pos"):
        if key not in rings or type(pos) is not int or pos in rings[key][1]:
            raise ValueError("unmatched or repeated ring position")
        rings[key][1][pos] = atom
    for values, atom_ids in rings.values():
        ids = list(atom_ids.values())
        if len(ids) not in (5, 6) or len(set(ids)) != len(ids):
            raise ValueError("expected five or six distinct ring atoms")
        mol = by_atom(ids[0])
        mol.rings.append((tuple(mol.local(i) for i in ids), values))
    for table in ("pair_12_6_es_term", "exclusion"):
        for a, b in rows(table, "p0,p1"):
            mol = by_atom(a)
            mol.exclusions.add((mol.local(min(a, b)), mol.local(max(a, b))))
    for mol, (key, val) in keyed("ud2_metadata", "key,value"):
        mol.metadata[key] = val
    for mol, (key, val) in keyed("ud2_sdf_properties", "key,value"):
        mol.properties.append((key, val))
    for mol, (a, b, stereo) in keyed("ud2_bond_stereo", "bond_p0,bond_p1,stereo"):
        mol.stereo[mol.local(a), mol.local(b)] = stereo
    for mol, (idx, charge) in keyed("ud2_formal_charges", "atom_id,formal_charge"):
        if type(charge) is not int:
            raise ValueError("nonintegral formal charge")
        mol.atoms[mol.local(idx)].formal = charge
    for (idx,) in rows("ud2_atom_aromatic", "atom_id"):
        mol = by_atom(idx)
        mol.atoms[mol.local(idx)].aromatic = True
    for mol, (idx,) in keyed("ud2_root_atoms", "atom_id"):
        mol.roots.append(mol.local(idx))
    for mol, (tid, i, j, k, l, angle, mobile) in keyed(
            "ud2_torsions", "torsion_id,atom_i,atom_j,atom_k,atom_l,dihedral_value,mobile_atoms",
            "ORDER BY torsion_id"):
        ids = tuple(mol.local(a) for a in (i, j, k, l))
        moving = tuple(mol.local(int(a)) for a in (mobile or "").split(",") if a.strip())
        if len(set(ids)) != 4 or len(set(moving)) != len(moving) or tid in mol.torsions:
            raise ValueError("invalid torsion, repeated key or repeated moving atom")
        finite(angle)
        mol.torsions[tid] = Torsion(ids, math.radians(angle), moving)
    if use_ranges:
        for mol, (tid, lo, hi) in keyed("ud2_torsion_ranges", "torsion_id,range_lo,range_hi"):
            finite(lo, hi)
            if tid not in mol.torsions or lo == hi:
                raise ValueError("missing torsion or empty interval")
            intervals = [(lo, hi)] if lo < hi else [(lo, 180.0), (-180.0, hi)]
            mol.torsions[tid].ranges.extend((math.radians(a), math.radians(b)) for a, b in intervals)
    for i, j, k, l, kind, tolerance, share in rows(
            "ud2_torsion_penalties", "atom_i,atom_j,atom_k,atom_l,kind,tolerance,weight_share"):
        mol = by_atom(i)
        finite(tolerance, share)
        if (kind not in (0, 1, 2) or share < 0 or tolerance < 0
                or (kind != 2 and tolerance >= (90 if kind == 0 else 60))):
            raise ValueError("invalid torsion potential")
        mol.penalties.append((*(mol.local(a) for a in (i, j, k, l)), kind, math.radians(tolerance), share))
    for mol in molecules.values():
        # The external pose database is keyed by SDF title, including empty titles.
        mol.name = mol.metadata.get("original_name") or mol.metadata.get("molecule_name") or ""
        for t in mol.torsions.values():
            if not t.ranges:
                t.ranges.append((-math.pi, math.pi))
    return sorted(molecules.values(), key=lambda m: m.key)


def load(path, *, receptor=False, use_ranges=True, strict=True):
    path = Path(path).resolve(strict=True)
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            return read_rows(db, path, receptor, use_ranges, strict)
    except (sqlite3.Error, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def selected_poses(path, ligand, max_poses):
    """Read one ligand's ranked poses in input atom order, preserving external order."""
    path = Path(path).resolve(strict=True)
    result = []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        sql = "SELECT rank, xyz FROM selected_poses WHERE name = ? ORDER BY rank"
        for rank, text in db.execute(sql, (ligand.name,)):
            if type(rank) is not int or rank != len(result) or rank >= max_poses:
                raise ValueError(f"{ligand.name}: invalid selected pose rank {rank}")
            if not isinstance(text, str):
                raise ValueError("expected space-delimited coordinates")
            values = [float(x) for x in text.split()]
            finite(*values)
            if len(values) != 3 * ligand.size:
                raise ValueError(f"{ligand.name}: incorrect selected atom count")
            result.append(list(zip(*[iter(values)] * 3, strict=True)))
    return result
