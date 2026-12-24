"""Reproduce CPU output file boundaries independently of worker allocation."""
from ctypes import c_float
from itertools import combinations


MIB = 1 << 20


def search_torsions(mol):
    """Mirror Torsion::in_search without discarding rotations needed for affinity and FF."""
    for rotor in mol.torsions.values():
        _, left, right, _ = rotor.atoms
        moving = [i for i in rotor.mobile if i != left and i != right]
        if not moving or any(mol.atoms[i].kind != 0 for i in moving):
            yield rotor
            continue
        if (left in rotor.mobile) == (right in rotor.mobile):
            yield rotor
            continue
        donor = mol.atoms[left if left in rotor.mobile else right]
        if len(moving) == 1 and donor.kind in (5, 7, 20):
            yield rotor


def groups(ligands):
    """Stable CPU size classes, with original DMS indices for ligand-specific settings."""
    bins = [[] for _ in range(5)]
    for i, mol in enumerate(ligands):
        n = sum(1 for _ in search_torsions(mol))
        category = max((mol.size - 1) // 40, (n - 1) // 8)
        bins[min(4, category)].append(i)
    return [indices for indices in bins if indices]


def capacity(host_bytes, pocket_atoms):
    """Original integer MiB conversions, returned as an exclusive byte limit."""
    if host_bytes <= 0:
        raise ValueError("cannot determine CPU memory budget")
    fixed_mib = (72 + 16*pocket_atoms) // MIB
    host_mib = int((host_bytes // MIB) * 0.95)
    return int((host_mib - fixed_mib) * 0.9) * MIB


def receptor_count(receptor, grid):
    """Count heavy atoms using the reference binary32 box, padded by 8 Å."""
    def real(x):
        return c_float(x).value

    limits = []
    for axis in "xyz":
        center = real(grid["center_" + axis])
        half = real(real(grid["size_" + axis]) / 2)
        limits.append((real(real(center - half) - 8), real(real(center + half) + 8)))
    return sum(1 for a in receptor.atoms if a.kind and
               all(lo <= real(v) <= hi for (lo, hi), v in zip(limits, a.xyz)))


def _fragments(mol):
    # Before the hydrogen-only split, both axis atoms belong to both fragments.
    root = set(mol.roots)
    base = root.copy()
    parts, nested = [], []
    for rotor in mol.torsions.values():
        axis = set(rotor.atoms[1:3])
        moving = set(rotor.mobile)
        if root & axis:
            base.update(axis)
            parts.append(moving | axis)
        else:
            nested.append((axis, moving))
    parts.append(base)
    for axis, moving in nested:
        for i, part in enumerate(parts):
            if axis <= part:
                parts[i] = (part & moving) | axis
                parts.append((part - moving) | axis)
                break
    return parts


def _short_paths(mol):
    adjacent = [set() for _ in mol.atoms]
    for a, b, _ in mol.bonds:
        adjacent[a].add(b)
        adjacent[b].add(a)
    for a in range(mol.size):
        within = {a}
        for _ in range(3):
            within = within.union(*(adjacent[b] for b in within))
        for b in within:
            if b > a:
                yield a, b


def _intra(mol):
    excluded = mol.exclusions or set(_short_paths(mol))
    memberships = [0] * mol.size
    for index, part in enumerate(_fragments(mol)):
        for i in part:
            memberships[i] |= 1 << index
    heavy = (i for i, atom in enumerate(mol.atoms) if atom.kind)
    return sum(1 for i, j in combinations(heavy, 2)
               if not memberships[i] & memberships[j] and (i, j) not in excluded)


def ligand_bytes(mol, pocket_atoms, chains, *, upper=False):
    """Sum topology, pair arrays, pose state, gradients, Hessians and clustering."""
    active = list(search_torsions(mol))
    n = mol.size
    d = len(active)
    rotated = sum(len(t.mobile) for t in active)
    ranges = sum(len(t.ranges) for t in active)
    heavy = sum(a.kind != 0 for a in mol.atoms)
    intra = heavy*(heavy - 1)//2 if upper else _intra(mol)
    pairs = heavy*pocket_atoms + intra
    triangle = (7+d)*(8+d)//2
    shared = 272 + 8*n + 24*d + 4*rotated + 8*ranges + 12*pairs
    per_chain = 508 + 72*n + 44*d + 4*triangle + 4*(chains-1)
    return shared + chains*per_chain


def batches(ligands, pocket_atoms, chains, limit):
    """Greedily pack a stable class. Avoid enumerating pairs when all fit."""
    for group in groups(ligands):
        if sum(ligand_bytes(ligands[i], pocket_atoms, chains, upper=True)
               for i in group) < limit:
            yield group
            continue
        batch = []
        used = 0
        for i in group:
            need = ligand_bytes(ligands[i], pocket_atoms, chains)
            if need >= limit:
                raise ValueError(f"ligand {i} alone exceeds the batch memory budget of {limit} bytes")
            if used + need >= limit:
                yield batch
                batch = []
                used = 0
            batch.append(i)
            used += need
        if batch:
            yield batch
