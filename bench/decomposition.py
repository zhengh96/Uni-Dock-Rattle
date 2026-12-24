"""Audit each printed atom and residue of the unmodified TYK2 integration fixture."""

import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from rdkit import Chem


TERMS = ("gauss1", "gauss2", "repulsion", "hydrophobic", "hbond", "arom_contact", "polar_env")
UNIT = Decimal("0.0001")


def components(mol, prefix, length, terms=TERMS):
    def array(key):
        text = mol.GetProp(prefix + "_" + key).split()
        if len(text) != length or not length:
            raise ValueError(f"{prefix} {key} has wrong size")
        values = [Decimal(x) for x in text]
        if any(not x.is_finite() or x.as_tuple().exponent != -4 for x in values):
            raise ValueError(f"{prefix} {key} is not a finite four-place decimal")
        return values

    columns = [array(k) for k in ("inter_energy", *terms)]
    old = complete = Decimal(0)
    for total, *row in zip(*columns, strict=True):
        old = max(old, abs(total - sum(row[:5])))
        complete = max(complete, abs(total - sum(row)))
    # Half of the last place for every component, plus half for the total.
    tolerance = UNIT * len(columns) / 2
    if complete > tolerance:
        raise ValueError(f"{prefix} energy does not reconcile: {complete} exceeds {tolerance}")
    return dict(n=length, five_term=float(old), full=float(complete), allowance=float(tolerance))


def audit(path):
    rows = []
    for mol in Chem.SDMolSupplier(str(path), removeHs=False):
        if mol is None or mol.GetNumAtoms() != 35 or mol.HasProp("atom_elec") or mol.HasProp("residue_elec"):
            raise ValueError("not a default-weight TYK2 result")
        length = len(mol.GetProp("residue_labels").split())
        rows.append(dict(atom=components(mol, "atom", 35), residue=components(mol, "residue", length)))
    if not rows:
        raise ValueError("no poses")
    return dict(sdf_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), poses=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("reference", "candidate", "report"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    result = dict(terms=TERMS, reference=audit(args.reference), candidate=audit(args.candidate))
    args.report.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
