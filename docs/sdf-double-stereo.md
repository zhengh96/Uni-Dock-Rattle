# 3D double-bond stereo in SDF output

The numerical engine supplies a pose in DMS atom order. For the output atom
subset, the writer installs the 3D conformer and asks RDKit to set directions
on the single bonds adjacent to double bonds. The SD writer can then emit a
normal V2000 double bond whose geometry is interpreted from the coordinates.
Without those directions RDKit 2026.09.3 emitted stereo flag 3 for a resolved
imine, causing readers to treat it as explicitly unknown.

The sparse DMS table `ud2_bond_stereo` stores V2000 flags. A crossed double
bond (3) or wavy single bond (4) retains its unknown designation in either
endpoint order. Wedge and dash flags (1 and 6) describe an input depiction,
so they cannot establish the orientation of a docked pose. The pinned
upstream `bd2c5a8` follows the same orientation rule in
`unidock/unidock_engine/src/format/sdf_writer.cpp`. The adapter uses V2000
values here. Numeric RDKit `BondDir` enum values have different meanings.
Missing annotations cannot recover uncertainty discarded during preprocessing.

## Regression and limits

All ten archived 5SAK candidate poses at `50956b0`, seed 1234567, originally
reloaded with `STEREOANY`. Their DMS lacks a stereo table. The imine has an
explicit hydrogen. The observed dihedral for zero-based atoms 18, 0, 13 and
12 was between −2.149° and −2.128°. Rewriting the same rounded coordinates
changed only bond 1–14 from stereo flag 3 to 0 in each V2000 connection
table. RDKit recovered Z with and without hydrogen removal, matching the
ten original-engine assignments. Synthetic tests cover true Z-to-E changes
for both alkene and imine, explicit unknowns and a collinear substituent.

For the private regression, point the following variables at the archived
ligand DMS, the original candidate SDF and the reference SDF. The test reads
the original files and emits new records in memory.

```sh
export STEREO_5SAK_DMS="$INPUTS/PoseBuster/5SAK/ligand.dms"
export STEREO_5SAK_CANDIDATE="$RUNS/pb-50956b0/1234567/PoseBuster/5SAK/out/ligand_1.sdf"
export STEREO_5SAK_BASELINE="$RUNS/baseline-redock/1234567/PoseBuster/5SAK/out/ligand_1.sdf"
python3 -m pytest -q tests/test_output_stereo.py
```

The adapter does not optimize geometry, restore input stereochemistry, or
correct an inverted pose. RDKit interprets the final coordinates, including
the usual SDF coordinate rounding. The regression measures serialization
on one archived complex and does not establish a new docking success rate.
