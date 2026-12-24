"""Audit all common inputs with the candidate reader before any scientific comparison."""

import argparse
from collections import Counter
import json
from pathlib import Path

from bench.run import digest
from ud2.dms import load


def audit(root):
    manifest = root / "evaluation.json"
    data = json.loads(manifest.read_text())
    if data["errors"] or not data["systems"]:
        raise ValueError("incomplete corpus")
    totals = Counter()
    for key, spec in data["systems"].items():
        folder = root / "inputs" / key
        for role in ("ligand", "receptor"):
            file = folder / f"{role}.dms"
            if digest(file) != spec[role]:
                raise ValueError(f"digest mismatch for {file}")
            molecules = load(file, receptor=role == "receptor")
            if role == "ligand":
                names = {m.name for m in molecules}
                if names != set(spec["molecules"]) or len(names) != len(molecules):
                    raise ValueError(f"identity mismatch for {key}")
            elif len(molecules) != 1:
                raise ValueError(f"expected one receptor for {key}")
            totals[role + "s"] += len(molecules)
            for m in molecules:
                totals[role + "_atoms"] += len(m.atoms)
                totals[role + "_bonds"] += len(m.bonds)
                totals["torsions"] += len(m.torsions)
                totals["penalties"] += len(m.penalties)
    return dict(manifest=digest(manifest), counts=totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    print(json.dumps(audit(parser.parse_args().root), indent=2, sort_keys=True))
