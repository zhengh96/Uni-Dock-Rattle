# Check two ordinary single-ligand search outputs offline

Use [preview_user.py](../scripts/preview_user.py) for **your own prepared
ligand** and two saved CPU screen outputs. Copy just this trusted script
to a clean directory. The reader uses CPython 3.12 with SQLite
`deserialize` support and RDKit (tested with 2026.09.3). It needs no
checkout, engine, compiler, package or network access.

For the fixed propane and TYK2 demos, keep using their stronger
[portable receipt](preview-portable.md) and [example verification](community-input.md).
For build evidence, retain the native capture and use the package digests
and [first-runtime check](first-runtime.md); the older native readback guide
is a private historical record, not included in this release.

## Run the check

Before the searches, save the ligand DMS SHA-256 independently. Use a
complete, closed SQLite file with no pending journal or WAL changes.
Keep the same package, interpreter, receptor, ligand, seed, CPU count
and settings. Use `Settings.task: screen` with no bias, external poses
or force-field minimization. Leave `Advanced.ff_minimize_steps` at zero.
Static force-field scoring is supported. Set `Advanced.num_pose` explicitly. Run
the [ordinary CLI](../README.md#distribution-and-upstream-dispatcher)
in two fresh working directories. Keep both commands, successful exit
statuses, inputs and logs separately. Preserve failed attempts.

Point the reader at the two **output directories** selected by
`Outputs.dir`. Keep all other files, including this report, outside
those directories. In this example the input is `my.input.dms`, the only
file in each directory is `my.input_1.sdf`, and the configured upper
limit is three poses. Use the original digest, not a new one computed
from files received for review.

```bash
set -euo pipefail
umask 077
set -C
python3.12 -I -B preview_user.py data/my.input.dms first/out second/out \
  --ligand-sha256 "${LIGAND_SHA256:?use the saved pre-run digest}" \
  --num-pose 3 > checked.json
```

Require exit zero and a complete JSON report. A missing result, nonzero
exit or empty redirection leaves the check unresolved. Keep the report
and its SHA-256 separately from the files under review. The report names
the ligand and repeated SDF digests, RDKit version, configured limit,
actual count per search, Vina scores and any static force-field energies
by zero-based index. It omits paths, titles and coordinates. Keep diagnostic
logs private.

## What is checked

* The supplied ligand digest covers the bytes opened in memory. The
  DMS must contain exactly one molecule with contiguous particle IDs.
  An optional molecule index must cover the whole atom table. Formal
  charges default to zero. The expected title uses `original_name`,
  then `molecule_name`, then the empty string. Vina hydrogen labels must
  agree with atomic numbers.
* Each directory must contain exactly one regular file named from the
  ligand stem. Extra entries including hidden files and empty directories
  fail. The two files must have distinct filesystem identities and
  identical bytes. The input file, output directories and SDF entries
  cannot themselves be symbolic links. Use quiescent copies.
* RDKit parses the shared bytes once, retaining explicit hydrogen atoms
  and the written bond orders. Every pose must have one finite 3D
  conformer, the expected title and molecule tag, ordered elements,
  formal charges, bonds and heavy atom count. Orders 1–4 denote single,
  double, triple and aromatic bonds. The check requires all atoms in
  the SDF and rejects a shortened `sdf_natom` projection.
* For each pose, the [writer](../ud2/output.py) includes five
  `ud2_heavy_*` columns whenever the ligand has heavy atoms. The reader
  checks the `type` column against the pinned DMS `vina_type` values in
  particle order with hydrogens omitted. The binary `class` flags must
  stay fixed across poses and sum to `ud2_n_class`. The `apolar`, `polar`
  and `hbond` columns each need one finite nonnegative value per heavy
  atom with four decimal places. Contact values can vary between poses.
  The reader does not recompute [site classes](../physics/src/topology.rs)
  or [contacts](../physics/src/score.rs).
* Ordinary Linux SDF records end in a `$$$$` line with LF. The reader
  rejects repeated property headers, missing ranks, empty files and
  more than `num_pose` records. Fewer poses than the limit can be valid.
  Vina pose scores must be nondecreasing. Ties are allowed.
* Standard Vina and UD2 scalar fields must be finite and use the writer's
  three decimal places. The affinity and binding free energy must agree.
  The reader checks the label total and, when present, the three pose
  components against their respective totals. Each sum allows 0.002
  kcal/mol for four decimal roundings plus four times the sum of the
  four binary64 spacings for arithmetic and conversion. This consistency
  check does not recompute energies or check Vina atom and residue arrays.

## Static force-field scoring

With parameters on both sides, the [host](../ud2/forcefield.py) sends
the force field even at zero steps. The [evaluator](../physics/src/forcefield.rs)
then scores the unchanged pose. The [output path](../physics/src/pipeline.rs)
can therefore include five force-field scalars for every pose without
minimization. The reader accepts complete groups or no force-field group
at all. The torsion offset must stay constant across the ligand's poses.
It checks both equalities under the two torsion energy conventions (legacy
zero and the offset-corrected total).

* `ff_total_energy` equals `ff_interaction_energy` plus `ff_intra_ligand_energy`.
* `ff_total_energy` equals `ud2_ff_total_dms_torsion` plus `ud2_ff_torsion_offset`.

Each equality allows 0.0015 kcal/mol for three decimal roundings plus
four times the sum of the five binary64 spacings. With decomposition
on, all eight `atom_ff_*` columns must contain one finite four-place
value per atom. The per-atom total must match its seven terms within
0.0004 kcal/mol plus the same spacing allowance over those eight values.
The sum of atom totals must match the molecular total within the
[writer's tolerance](../ud2/output.py) plus the rounding allowance of
0.0005 kcal/mol for the molecular total and 0.00005 kcal/mol per atom.

Internal minimization emits `opt_ff_vina_affinity_score`. Cartesian
minimization emits `ff_minimize_*` even if a failed first step leaves
no optimized affinity. Either marker, including zero accepted steps,
fails this check. The reader also rejects `ud2_bias_energy`. Removing
every marker could hide a different calculation. Retain the original
settings and process records for that reason.

## Limits

The [host](../ud2/output.py) checks the exact count in the numerical
program's response before writing the SDF. The ordinary [CLI log](../ud2/cli.py)
keeps the task and output paths only. Losing the same whole final record
from both copies can leave a valid shorter prefix. Preserve the original
count and file digest independently at collection when later transfer
checks matter.

Two matching outputs can both be stale, copied, or generated by another
program. The SDF cannot bind the receptor, configuration, executable or
the exact ligand coordinates. The digest pins the supplied DMS, while the
comparison checks the ligand identity visible in the output. The checker
does not assess stereochemistry, motion, chemical validity, docking
accuracy, performance or verified CPU time share.

## Regression evidence

The [94 synthetic tests](../tests/test_preview_user.py) run with pytest
and the reader dependencies. From the root of a copy containing only
`scripts/preview_user.py` and `tests/test_preview_user.py`, run

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3.12 -B -m pytest -q -c /dev/null \
  --noconftest --rootdir=. -p no:cacheprovider tests/test_preview_user.py
```

The Linux tests include a charged ligand, an aromatic ring with an
explicit hydrogen, two ambiguous input identities, both copies carrying
the same corrupted score, a shared inode, a changed second file and
extra directory entries. An isolated invocation uses an empty executable
search path. In a separate host integration check, the Python writer
at `ee20bdc` wrote two poses per file from synthetic responses and the
portable propane input. The reader accepted both files outside the source
tree. With the writer at `dc43e59`, artificial force-field responses
passed with and without decomposition. An internal optimization and a
Cartesian bond-limit stop with zero accepted steps both triggered exit 2.
No docking program ran in these checks.

At `380a3808`, 18 controls exposed unchecked heavy atom data. They
include a changed Vina type with unchanged elements, bonds and title,
a missing final column in both copies, nonfinite contacts and a class
swap preserving the count. The updated reader rejected all 18. It also
accepted two files produced by that revision's Python writer from a
synthetic two-pose response with a configured limit of three.

An independent Linux replay of the [historical TYK2 example](preview-runtime.md#identity-and-limits)
exposed a false rejection at `dc43e59`. The reader mistook static force-field
properties for minimization. Reader `3698765` accepted both saved EJM42
outputs, with three poses per file and identical SDF SHA-256
`224df08cc8c34bef4283f07d3871a20adf21233f615b0639940b4fb829172dff`.
This known installation fixture checks compatibility only.
