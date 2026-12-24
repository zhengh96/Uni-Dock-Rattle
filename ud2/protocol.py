"""Serialize validated, locally indexed DMS records. Coordinates use round-trip decimal."""


def write_molecule(stream, mol):
    print(mol.size, len(mol.bonds), len(mol.torsions), len(mol.exclusions), len(mol.penalties),
          file=stream)
    for a in mol.atoms:
        print(*a.xyz, a.element, a.charge, a.kind, a.formal, int(a.aromatic), file=stream)
    for i, j, _ in mol.bonds:
        print(i, j, file=stream)
    for t in mol.torsions.values():
        print(*t.atoms, t.start, len(t.mobile), *t.mobile, len(t.ranges),
              *(v for interval in t.ranges for v in interval), file=stream)
    for i, j in sorted(mol.exclusions):
        print(i, j, file=stream)
    for row in mol.penalties:
        print(*row, file=stream)


def pocket_bounds(pocket):
    center = [pocket[f"center_{a}"] for a in "xyz"]
    half = [pocket[f"size_{a}"] / 2.0 for a in "xyz"]
    if any(s <= 0 for s in half):
        raise ValueError("nonpositive box dimension")
    low = [c - h for c, h in zip(center, half)]
    high = [c + h for c, h in zip(center, half)]
    return low, high


def write_batch(stream, pocket, receptor, ligands, angular=True, selected=None):
    low, high = pocket_bounds(pocket)
    print("RD3", *low, *high, int(angular), file=stream)
    write_molecule(stream, receptor)
    print(len(ligands), file=stream)
    for mol in ligands:
        write_molecule(stream, mol)
        print(len(mol.anchors), len(mol.rings), file=stream)
        for row in mol.anchors:
            print(*row, file=stream)
        for indices, values in mol.rings:
            print(len(indices), *indices, *values, file=stream)
        poses = selected[mol.key] if selected is not None else []
        print(len(poses), file=stream)
        for pose in poses:
            if len(pose) != mol.size:
                raise ValueError("pose length mismatch")
            for xyz in pose:
                print(*xyz, file=stream)
