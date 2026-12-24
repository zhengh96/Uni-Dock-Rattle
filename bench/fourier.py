"""Independent DMS torsion check with SQL, RDKit dihedrals and NumPy."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import sqlite3

import numpy as np
from rdkit import Chem
from rdkit.Chem import rdMolTransforms

from bench.run import digest, save


def audit(path, reference, candidate):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        coords = db.execute("SELECT x,y,z FROM particle ORDER BY id").fetchall()
        records = db.execute("SELECT p0,p1,p2,p3,phi0,fc0,fc1,fc2,fc3,fc4,fc5,fc6 "
                             "FROM dihedral_trig_term t JOIN dihedral_trig_param p ON p.id=t.param").fetchall()
    conf = Chem.Conformer(len(coords))
    for i, point in enumerate(coords):
        conf.SetAtomPosition(i, point)
    phi = np.array([rdMolTransforms.GetDihedralRad(conf, *row[:4]) for row in records])
    fc = np.array([row[5:] for row in records])
    phase = np.deg2rad([row[4] for row in records])
    cosine = np.cos(np.outer(phi, np.arange(1,7)) - phase[:,None])
    standard = fc[:,0] + np.sum(fc[:,1:] * cosine, axis=1)
    legacy = fc[:,0] + np.sum(fc[:,1:] * (1.0 + cosine), axis=1)
    offset = math.fsum(fc[:,1:].flat)
    if not math.isclose(math.fsum(legacy - standard), offset, abs_tol=1e-10):
        raise ValueError("offset is not a constant")
    terms = np.zeros(len(coords))
    for rec, e in zip(records, legacy):
        terms[[rec[1],rec[2]]] += 0.5*e
    result = dict(ligand=digest(path), rows=len(records), dms=math.fsum(standard),
                  with_offset=math.fsum(legacy), offset=offset, observations={})
    for key, sdf in (("reference",reference), ("candidate",candidate)):
        (mol,) = Chem.SDMolSupplier(str(sdf), sanitize=False, removeHs=False)
        if np.max(np.abs(mol.GetConformer().GetPositions() - coords)) > 0.0001:
            raise ValueError("fixed coordinates changed")
        values = np.array(list(map(float, mol.GetProp("atom_ff_torsion").split())))
        if values.shape != terms.shape or not np.all(np.isfinite(values)):
            raise ValueError("invalid torsion vector")
        error = float(np.max(np.abs(values - terms)))
        if error > 0.0001:
            raise ValueError(f"{key}: incompatible legacy allocation {error}")
        obs = result["observations"][key] = dict(sdf=digest(sdf), maximum_per_atom_error=error,
                                                 torsion_sum=math.fsum(values))
        if key == "candidate":
            obs["total"] = float(mol.GetProp("ff_total_energy"))
            obs["corrected"] = float(mol.GetProp("ud2_ff_total_dms_torsion"))
            if (abs(float(mol.GetProp("ud2_ff_torsion_offset")) - offset) > 0.000501 or
                    abs(obs["total"] - obs["corrected"] - offset) > 0.001001):
                raise ValueError("incorrect reported offset")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("ligand", "reference", "candidate", "output"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    report = audit(args.ligand, args.reference, args.candidate)
    save(report, args.output)
    print(json.dumps(report, indent=2))
