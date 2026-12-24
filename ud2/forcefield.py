"""Read bonded DMS terms and validate the molecular graph independently of Vina."""

from contextlib import closing
from dataclasses import dataclass, field
from itertools import combinations
import math
import sqlite3
import warnings

from .dms import finite


@dataclass(slots=True)
class Parameters:
    atoms: list = field(default_factory=list)
    excluded: set = field(default_factory=set)
    pairs: list = field(default_factory=list)
    stretches: list = field(default_factory=list)
    bends: list = field(default_factory=list)
    torsions: list = field(default_factory=list)
    frozen: set = field(default_factory=set)


def pair(a, b):
    return (min(a, b), max(a, b))


def validate(mol, p):
    neighbors = [set() for _ in mol.atoms]
    bonds = set()
    for a, b, _ in mol.bonds:
        bonds.add(pair(a, b))
        neighbors[a].add(b)
        neighbors[b].add(a)
    stretches = {pair(i, j) for i, j, r, k in p.stretches if r > 0 and k > 0}
    if len(stretches) != len(p.stretches):
        raise ValueError("invalid or repeated bond potential")
    angles = {(a, b, c) for b, adj in enumerate(neighbors) for a, c in combinations(sorted(adj), 2)}
    bends = {(min(i,k), j, max(i,k)) for i,j,k,theta,f in p.bends if 0 < theta <= math.pi+1e-5 and f >= 0}
    if len(bends) != len(p.bends):
        raise ValueError("invalid or repeated angle potential")
    if (stretches or bends) and (bonds != stretches or angles != bends):
        raise ValueError("harmonic terms do not cover the bond graph")
    close = bonds | {(i,k) for i,_,k in angles}
    special = {pair(i,j) for i,j,*_ in p.pairs}
    if len(special) != len(p.pairs) or close & special or not close <= p.excluded:
        raise ValueError("invalid short-range exclusions or duplicate 1-4 pair")
    torsions = {tuple(t[:4]) for t in p.torsions}
    covered = close | special
    for j, k in bonds:
        for i in neighbors[j] - {k}:
            for l in neighbors[k] - {j, i}:
                if pair(i,l) not in covered:
                    raise ValueError(f"missing 1-4 pair {i}, {l}")
                if (i,j,k,l) not in torsions and (l,k,j,i) not in torsions:
                    raise ValueError(f"missing proper dihedral {i}, {j}, {k}, {l}")


def read(path, molecules, *, receptor=False):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "nonbonded_param" not in tables or not db.execute("SELECT 1 FROM nonbonded_param LIMIT 1").fetchone():
            return {}
        by_id = {}
        params = {}
        for mol in molecules:
            params[mol.key] = Parameters()
            for i in range(mol.offset, mol.offset+mol.size):
                by_id[i] = mol
        merged = not receptor and len(molecules) > 1 and all(m.merged for m in molecules)
        sql = ("SELECT p.id,p.anum,p.charge,p.x,p.y,p.z,n.sigma,n.epsilon,p.nbtype,n.id FROM particle p "
               "LEFT JOIN nonbonded_param n ON p.nbtype=n.id ORDER BY p.id")
        seen = set()
        untyped = {}
        for i, element, q, x, y, z, sigma, epsilon, kind, param in db.execute(sql):
            mol = by_id.get(i)
            if mol is None or i in seen or mol.atoms[mol.local(i)].element != element:
                raise ValueError("inconsistent force field atom identities")
            seen.add(i)
            if sigma is None and epsilon is None:
                if merged:
                    if param is not None or type(kind) is not int or kind < -1:
                        raise ValueError("invalid merged nonbonded parameter or type")
                    if kind == -1:
                        untyped[mol.key] = untyped.get(mol.key, 0) + 1
                continue
            finite(q, x, y, z, sigma, epsilon)
            if min(sigma, epsilon) < 0:
                raise ValueError("negative Lennard-Jones parameters")
            params[mol.key].atoms.append((q, sigma, epsilon, x, y, z))
        if len(seen) != len(by_id):
            raise ValueError("force field and input particles differ")
        partial = set()
        for mol in molecules:
            if untyped.get(mol.key, 0) not in (0, mol.size):
                raise ValueError("mixed negative sentinel and atom types")
            n = len(params[mol.key].atoms)
            if n == 0 and not merged:
                del params[mol.key]
            elif n != mol.size:
                if not merged:
                    raise ValueError(f"partial nonbonded parameters for {mol.name}")
                partial.add(mol.key)
        if partial and len(partial) == len(params):
            if not any(p.atoms for p in params.values()):
                return {}
            raise ValueError("partial nonbonded parameters without any complete ligand")
        if receptor or not params:
            return params

        def owner(i):
            if type(i) is not int or i not in by_id:
                raise ValueError("invalid force field atom index")
            return by_id[i]

        if "ud2_template_core" in tables:
            for (i,) in db.execute("SELECT atom_id FROM ud2_template_core"):
                m = owner(i)
                if m.key in params:
                    params[m.key].frozen.add(m.local(i))
        if "exclusion" in tables:
            for i, j in db.execute("SELECT p0,p1 FROM exclusion"):
                m = owner(i)
                if m.key in params:
                    if i == j:
                        raise ValueError("self exclusion in ligand")
                    params[m.key].excluded.add(pair(m.local(i), m.local(j)))
        for table, attr, n, columns in (
            ("pair_12_6_es", "pairs", 2, "aij bij qij"),
            ("stretch_harm", "stretches", 2, "r0 fc"),
            ("angle_harm", "bends", 3, "theta0 fc"),
            ("dihedral_trig", "torsions", 4, "phi0 fc0 fc1 fc2 fc3 fc4 fc5 fc6"),
        ):
            if f"{table}_term" not in tables:
                continue
            if f"{table}_param" not in tables:
                raise ValueError(f"missing {table} parameters")
            fields = [f"t.p{i}" for i in range(n)] + ["p." + name for name in columns.split()]
            sql = (f"SELECT {','.join(fields)} FROM {table}_term t LEFT JOIN "
                   f"{table}_param p ON t.param=p.id ORDER BY t.rowid")
            for row in db.execute(sql):
                m = owner(row[0])
                if m.key not in params:
                    continue
                ids = tuple(m.local(i) for i in row[:n])
                if len(set(ids)) != n:
                    raise ValueError(f"repeated index in {table}")
                values = list(row[n:])
                finite(*values)
                if n > 2:
                    values[0] = math.radians(values[0])
                getattr(params[m.key], attr).append((*ids, *values))
        for mol in molecules:
            if mol.key in params:
                # Exclusions also define Vina topology and can occur without a field.
                p = params[mol.key]
                if p.atoms or p.pairs or p.stretches or p.bends or p.torsions:
                    validate(mol, p)
                if mol.key in partial:
                    del params[mol.key]
        return params


def prepare(cfg, ligands, receptor):
    # Merged DMS parameters share the global atom offsets of the input file.
    ligand_path, receptor_path = (cfg.ligand, cfg.receptor) if ligands[0].merged else cfg.ff_files
    lig = read(ligand_path, ligands)
    rec = read(receptor_path, [receptor], receptor=True) if lig else {}
    if cfg.ff_steps and (not rec or (not ligands[0].merged and len(lig) != len(ligands))):
        raise ValueError("minimization requires complete force field parameters on both sides")
    if not rec:
        return None
    if cfg.constrained and len(cfg.constrained) != len(ligands):
        raise ValueError("mismatched number of atom constraint lists")
    for j, mol in enumerate(ligands):
        frozen = cfg.constrained[j] if cfg.constrained else ()
        if any(type(i) is not int or not 0 <= i < mol.size for i in frozen):
            raise ValueError("invalid frozen atom")
        if mol.key not in lig:
            warnings.warn(f"ligand {mol.key} lacks complete nonbonded parameters, "
                          "using Vina only without force-field scoring or minimization", stacklevel=2)
            continue
        p = lig[mol.key]
        if cfg.ff_mode and (not p.stretches or not p.bends):
            raise ValueError("Cartesian minimization needs stretches and bends")
        if not cfg.fixed:
            p.frozen.clear()
        p.frozen.update(frozen)
    return rec[receptor.key].atoms, lig


def write(stream, data, cfg, molecules):
    if data is None:
        return
    rec, lig = data
    print("FF1", cfg.ff_steps, cfg.ff_mode, len(rec), file=stream)
    for atom in rec:
        print(*atom, file=stream)
    for mol in molecules:
        p = lig.get(mol.key)
        print(int(p is not None), file=stream)
        if p is None:
            continue
        for atom in p.atoms:
            print(*atom[:3], file=stream)
        print(len(p.frozen), *sorted(p.frozen), file=stream)
        for rows in (sorted(p.excluded), p.pairs, p.stretches, p.bends, p.torsions):
            print(len(rows), file=stream)
            for row in rows:
                print(*row, file=stream)
