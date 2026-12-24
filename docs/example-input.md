# Prepare a rigid search from your own structures

Use this [offline tool](../scripts/example_input.py) with a trusted
checkout and two structures you are allowed to use. No benchmark archive,
upstream checkout, original scoring executable or network access is needed
for preparation. Keep source structures, requests, receipts and outputs
private. Download access alone grants no redistribution rights.

## Supported structures

* One terminated 3D SDF record, C/H/O only, with at most 999 atoms and
  999 bonds. The input conformation stays rigid during translation and
  rotation. Reject every non-ring single bond with a heavy substituent
  on both sides. No torsions or torsional penalties are generated.
  The title and coordinates are retained. SD tags and stereo flags are
  outside the conversion, so check stereochemistry independently.
* One connected, fully protonated PDB receptor or pocket model, C/H/N/O
  only, with explicit elements and a complete CONECT graph including
  hydrogen bonds to their covalent parents and correct bond multiplicities.
  For this reader, repeat a target serial within one CONECT row for a
  double or triple bond. One complete direction is sufficient. When both
  directions are present their counts must agree. Do not split a given
  direction across rows. Supply alternating single and double bonds for
  aromatic rings. The DMS preserves that assignment.
  No alternate locations or MODEL blocks. Ordinary protein PDBs missing
  hydrogen coordinates or connectivity need external preparation first.
* Both graphs must be neutral at every atom and have explicit hydrogen
  atoms, standard neutral valences, no radicals, isotopes or coincident
  coordinates and at least two heavy atoms. Coordinates are in Å. Verify
  chemical identity, protonation, bond orders and geometry before use.
  No bond inference from proximity, pH prediction or protein repair runs.

## Prepare and verify offline

Use Linux Python 3.12 with SQLite serialization and the versions in
[requirements.txt](../requirements.txt). Set PROJECT to the absolute
checkout, LIGAND and RECEPTOR to the source paths and CX, CY and CZ to
the pocket center in the receptor frame. At least one receptor heavy
atom must lie inside the 20 Å cube. Start with a fresh private folder.

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
tool="${PROJECT:?}/scripts/example_input.py"
center=("${CX:?}" "${CY:?}" "${CZ:?}")
python3.12 -IB "$tool" prepare "${LIGAND:?}" "${RECEPTOR:?}" "$work/case" \
  --center "${center[@]}" >"$work/pin"
pin=$(cat "$work/pin")
mv "$work/case" "$work/moved"
python3.12 -IB "$tool" check "$LIGAND" "$RECEPTOR" "$work/moved" \
  --center "${center[@]}" --sha256 "$pin" >"$work/checked.json"
cmp "$work/moved/manifest.json" "$work/checked.json"
```

Retain the pin separately with the checkout identity. A second operator
can regenerate both SQLite DMS files, the relative-path YAML and the
`DOCK3` request from the original structures and compare every byte
against this pin. Require an unchanged environment for byte replay.
The check requires the pristine directory before any search. It repeats
the same preparation code and cannot validate the source chemistry.

For an optional search, supply an independently verified package and its
dependencies as described in the [runtime guide](../README.md). Preserve
the verified case and use fresh copies. The fixed fast screen uses one
CPU, seed 1234567, 64 chains, 20 proposals and at most ten poses.

```bash
runner=$(realpath "${PACKAGE:?}/bin/ud2")
for run in one two; do
  cp -R "$work/moved" "$work/$run"
  (cd "$work/$run" && python3.12 -IB "$runner" input.yaml)
done
digest=$(python3.12 -ISB -c 'import json,sys;print(json.load(sys.stdin)["files"]["data/ligand.dms"])' <"$work/checked.json")
python3.12 -IB "$PROJECT/scripts/preview_user.py" "$work/moved/data/ligand.dms" \
  "$work/one/out" "$work/two/out" --ligand-sha256 "$digest" --num-pose 10
```

The independent SDF reader (`scripts/preview_user.py`) checks the ligand graph,
pose count, score fields and repeated bytes. The commands above the
optional search do not invoke an engine.

## Scientific scope

The restricted connectivity rules follow
[ligand typing](https://github.com/dptech-corp/unidock-agent/blob/bd2c5a876ac95e2047f53b2faf5c34325614fa6e/unidock/unidock_processing/unidocktools/vina_atom_type.py)
and [receptor Vina-only typing](https://github.com/dptech-corp/unidock-agent/blob/bd2c5a876ac95e2047f53b2faf5c34325614fa6e/unidock/unidock_processing/unidocktools/unidock_receptor_topology_builder.py#L187-L266).
Following the [lightweight ligand preparation](https://github.com/dptech-corp/unidock-agent/blob/bd2c5a876ac95e2047f53b2faf5c34325614fa6e/unidock/unidock_processing/core/dms.py#L883-L955),
ligand partial charges use RDKit Gasteiger parameters. Missing or
nonfinite charges fail here. Receptor charges are zero by convention.
There is no force field, electrostatic receptor contribution or flexible
search. These SQLite files target the `ud2` reader only.

## UDR-EXAMPLEINPUT01 decision before testing

Use synthetic, explicit-hydrogen 3D SDF and PDB molecules only. Compare
the enriched SQLite graph, Vina types, formal and partial charges against
the input atom order and the pinned public upstream rules. Require the
saved single-worker request to match the bytes the real CLI hands to
the process launcher. Stop at that boundary. Reject missing information,
unsupported chemistry and changes to either source, pocket, input file
or recorded request. Retain failed test logs separately.

This is a preparation and portability check. No experimental structures,
held-out data, docking results, quality inference or performance claim
are involved.

## Observations

Plan `48d18264` preceded the first missing-module failure. A later
counterexample at `419cfb56` exposed an overriding SDF `_Name` property.
At `bcb2a6a8`, 29 [specialized tests](../tests/test_example_input.py)
and 131 adjacent tests passed on Linux Python 3.12.2, SQLite 3.46.0,
RDKit 2026.09.3 and PyYAML 6.0.5. The actual CLI request was captured
at the subprocess call. Running prepare and check outside the source
tree reproduced the moved case. No search or proof was run.

An offline cross-check compared four synthetic SDF/PDB pairs generated
with the test helper from `CCO` / `NCC(=O)O`, `Oc1ccccc1` / `CC(=O)N`,
`CC(=O)C` / `CC#N` and `O1CC1` / `CN(C)C`. All 39 ligand and 38 receptor
atom types matched the pinned rules. All ligand aromatic indices matched
and the upstream rotatable-bond and torsion-penalty lists were empty.
The comparison used the isolated receptor connectivity function on the
same parsed graph. It did not compare full upstream PDB preparation.
Private evidence index UDR-EXAMPLEINPUT01 has SHA-256
`91331e0e9e784478a14263e10b7ad794930f6610794fa2e6c8bc27ca2824e5c4`.

## Bond-order review

In `dc4b8a6a` a carbonyl reported twice from 3 to 4 and once or three
times from 4 to 3 was silently accepted as double. For a GLY test with
only a single forward report RDKit 2026.09.3 kept the single bond and
the neutral valence check rejected it. No automatic GLY repair was
observed. Injecting DATIVE directly into a molecule also passed the
old numeric order check. Both DATIVE and ZERO were already rejected on
SDF reload in the tested example. Both now fail explicit type checks.

At `389fc334` the directional checks and explicit aromatic bond controls
passed alongside the original suite (41 focused and 131 adjacent tests).
All four comparison pairs retained their prior manifest digests. Private
follow-up index UDR-EXAMPLEINPUT01-B has SHA-256
`ba3236cbfd3863cae06dd230e7d8ff2c77311f8a51a8ec398be2f831c4f454b4`.

## Native integration replay · UDR-EXAMPLELIVE01

The tool at `58748af8` was developed on `6a63aa98`. The Linux run used
integration commit `47875c0c`, which includes that tool and the updated
CLI. It reused the Rattle-built `dock` from `22add350` after checking the
unchanged native sources and executable SHA-256
`69ced6ace753d225df32ed2b0d193804e82e6ae6f826cd5b05865ec24da28878`.
RDKit added hydrogens to `CCO` (title `synthetic`) and `NCC(=O)O` and
embedded each with seed 137. Centering the box at the origin and moving
the case reproduced manifest `d7792118…`. Two searches outside the checkout
each returned ten poses. The independent reader confirmed the ligand
graph, finite scores and identical SDF bytes (SHA-256
`c07cdfb9e1211751a8527866f8bb9d20201b02df6b4b17256b7d0ef95ea56c4f`).
All 87 focused integration tests passed. This synthetic run used a copied
launcher, Python modules and executable. It did not test independent
installation, docking accuracy, speed or verified CPU share.
