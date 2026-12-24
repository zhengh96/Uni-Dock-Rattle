"""Check the geometric and graph assumptions of the torsion projection."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path

from rdkit import Chem
from rdkit.Chem.rdMolTransforms import GetDihedralRad

from bench.run import digest, save
from ud2.dms import load


def inspect(mol):
    adj = [set() for _ in mol.atoms]
    for i, j, _ in mol.bonds:
        adj[i].add(j)
        adj[j].add(i)
    conf = Chem.Conformer(mol.size)
    for i, a in enumerate(mol.atoms):
        conf.SetAtomPosition(i, a.xyz)
    for key, t in mol.torsions.items():
        a, b, c, d = t.atoms
        err = []
        if any(j not in adj[i] for i, j in ((a, b), (b, c), (c, d))):
            err.append("nonbonded_dihedral")
        side = {c}
        stack = [c]
        while stack:
            i = stack.pop()
            for j in adj[i]:
                if (i, j) != (c, b) and j not in side:
                    side.add(j)
                    stack.append(j)
        if b in side:
            err.append("cyclic_axis")
        if side != set(t.mobile):
            err.append("moving_set")
        angle = GetDihedralRad(conf, a, b, c, d)
        delta = abs(math.remainder(angle - t.start, math.tau))
        if not math.isfinite(delta) or delta > 0.001:
            err.append("initial_angle")
        yield key, delta, err


def audit(root, output):
    manifest = root / "evaluation.json"
    data = json.loads(manifest.read_text())
    if data["errors"]:
        raise ValueError("incomplete inputs")
    issues = {}
    count = Counter()
    maximum = 0
    for key, spec in data["systems"].items():
        path = root / "inputs" / key / "ligand.dms"
        if spec["ligand"] != digest(path):
            raise ValueError(f"{key}: changed ligand")
        for mol in load(path):
            count["molecules"] += 1
            for i, delta, err in inspect(mol):
                count["torsions"] += 1
                if math.isfinite(delta):
                    maximum = max(delta, maximum)
                if err:
                    issues[f"{key}/{mol.name}/{i}"] = err
                    count.update(err)
    save(dict(manifest=digest(manifest), counts=count, max_finite_delta=maximum, issues=issues), output)
    print(count, maximum)
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    audit(args.root, args.output)
