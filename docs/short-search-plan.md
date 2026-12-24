# SHORT01 • TYK2 compatibility diagnostic

Freeze this plan before collecting new runs. This is an exposed development
case. We have already seen the full-word screening controls below, their
SDFs and the direct DMS score. No blind testing or parameter selection.

Use only the [two pinned EJM42 files](community-tyk2.md), with known receptor
labelling issues. Compare the original CPU `bd2c5a8` (R) and host `f43ccc6`
with the historical native Rattle `0ffef7d` program (C). Respectively the
binary SHA-256 values are
`3df4b6115c30e32d81e22fbe359d52af5cffb65965d6b8034474cc3cd597ed56`
and `47cbcc985f2107c3bbf598e0c3922b49cd7591fc941d750bed0ad7b2eb657308`.
Use one CPU, one invocation per cell per engine, 30 s timeout and fresh
directories. Preserve every command, configuration, exit status, console log,
SDF and anomaly privately. No retries to improve an outcome.

## Schedule

The baseline is `screen`, `free`, one worker, box center
(−4.5569, 25.1376, −30.5847) Å, all sides 30 Å, decomposition enabled.
Use seed 9996, two chains, randomization on, one MC step, one local step,
one refinement step, two output poses maximum, zero FF minimization steps,
torsion library off, otherwise CLI defaults. Each variant starts here.

| Cell | Change | Purpose |
| --- | --- | --- |
| short | none | Recover R 0.510 and C 127.520 kcal/mol, check historical SDF hashes |
| warm | randomize false | Recover −5.419 and −5.465 and check hashes |
| input | task score | Direct DMS control |
| starts | task randomize | Compare zero-step emitted sets |
| wide | rmsd_limit 0 and energy_range 1e9 | Expose additional retained poses if available |
| raw | as wide with opt_steps and refine_steps both 0 | One-step outputs without local or final steps |
| local | as wide with refine_steps 0 | Sensitivity to the local step |
| refine8 | refine_steps 8 | Sensitivity to more final steps |
| mc8 | mc_steps 8 | Sensitivity to more search steps |

The last two contrasts spend more nominal steps. Neither equates evaluation
counts nor identifies a sufficient budget. No further sweep. Compare
the emitted coordinates in the receptor frame by ordered heavy-atom RMSD,
with the best bottleneck assignment over permutations for sets of equal
size. Report unequal cardinalities. Neither rank nor equal seed identifies
an internal chain. No internal acceptance or RNG draw is observed.

## Fixed coordinates and attribution

For every emitted short, warm and wide pose, and for the original ligand
coordinates, create one rank-zero `selected_poses` record, with the same
atom order as the DMS. Round the coordinates once to binary32 and encode
the resulting values exactly in decimal for both score tasks. Score each
record independently with each binary. Check ordered elements, charge,
bond endpoints and orders, empty ligand name, consecutive ranks, finite
energies and coordinates. Require fixed outputs to preserve every submitted
component within 0.0001 Å. SDF coordinates are printed to four decimals.
This checks common submitted coordinates and printed fidelity. The exact
pre-serialization search states are unavailable.

Compare `vina_pose_score` (kcal/mol), its inter, intra and penalty terms,
and affinity separately. Also inspect atom-level interaction decomposition
against `vina_pose_inter` (pose weights). Require the three printed pose
terms to add to the printed total within 0.0021 kcal/mol for the primary
comparison. Preserve all deviations and any failed call. No imputation.

For short rank zero, denote the two common structures by r and c, and
the original displayed gap by Δ = C_search − R_search = 127.010 kcal/mol.
Report all four fixed scores, both within-scorer gaps C(c) − C(r) and
R(c) − R(r), both same-coordinate scorer differences and each own-search
to fixed residual. Attribute the gross separation to the emitted structures
only if both within-scorer gaps retain the sign and at least 99% of Δ,
both same-coordinate differences are at most 0.01 in magnitude and both
own-search residuals are at most 0.1. Require valid identity and score
checks and a match to the original short SDFs. Otherwise leave attribution
open and retain the discrepant terms. These are diagnostic tolerances for
this large gap only. Even agreement leaves input interpretation outside the
observed controls, internal selection history and general score accuracy
unresolved. No performance or docking quality inference.
