# Importing receptor grid journals across ligand rows

[`CartesianRosterBatch`](../roundoff/src/CartesianRosterBatch.antt)
connects the [finite receptor roster](cartesian-roster.md) to
[`CartesianRows.Logs`](cartesian-indices.md). For an enabled ligand mask,
the reference visits original ligand indices in increasing order. Within
each row it visits every original nonzero-kind receptor index in the
closed, rounded padded pocket in increasing order. The reference keeps
exact squared separations of stored coordinates strictly below 64 Å².
It uses no grid or journal to decide membership.

## What is proved

One `Setup` fixes the model, pocket, finite ordered receptor sequence,
pocket answers and grid calls. `Scanned` relates model points to those
inputs and requires the reached pocket predicates. `Reached` requires
[`Checked`](cartesian-grid-source.md) only for indices in the row list.
There is no assumption of a successful build, a nonempty bucket, a
caller-supplied omission certificate or equality of the batches.

* `prepared_row` starts from the direct scan of the modeled
  `candidate_row` output. It proves equality of the complete prepared
  sequence to the grid strategy on the reference receptor list, including
  all potential misses. It also proves `SafeList` for the strategy.
  The same layout uses the returned roster throughout. Equality of that
  roster to the reference comes from `CartesianRoster.exact_roster`.
* `import_rows` accepts one incoming binary64 accumulator and a dependent
  journal for each such batch, with a `CartesianTraversal.Run` proof for
  each. Its three projections are the resulting `CartesianRows.Logs`,
  their `Valid` proof, and equality of the two lists of frames. Each
  frame holds the ligand ID, incoming accumulator, entire prepared list
  and its journal. `same_packet` transports the journal along the batch
  equality. The very same path transports its run proof. The caller can
  use the first two projections directly and rewrite frame observations
  using the third. This works even for arbitrary repeated row IDs.
* `exact_batch` takes the original positions selected by the ligand mask.
  It proves ordered equality of the actual journals' visited keys to the
  full reference, plus uniqueness and both directions of membership.
  Uniqueness uses these original positions. An arbitrary row list need
  not have distinct IDs.

The source and cast conditions include the ±16,384 Å bound on every
reached axis. A list with no enabled ligands requires no grid witnesses
and makes no assertion about grid construction. The host must still
connect the masks, model, returned calls, prepared values and journals
to the actual arrays and execution. The row starts are supplied as
observed after the individual walls. Their relation to preceding row
outputs, wall updates, gradients, and the remainder of the objective
requires separate evidence. This proof adds no CPU sample credit.

## Counterexamples

Use a pocket with bounds ±4 Å and a single nonzero-kind receptor at the
origin, except where specified. Unlisted coordinate components are zero.

| Change | Distinguishing input and consequence |
| --- | --- |
| Prepare row zero in place of the enabled row | Enable index 1 only and place both ligand points at the origin. The prepared left index is 1 even when the points coincide. |
| Require the prepared list to equal the full scan | At receptor x = 12 Å and ligand x = −12 Å the grid returns an empty bucket. A full scan prepares one miss. |
| Replace the ligand ID in a frame by zero | Use the preceding empty bucket for index 1. Its ID survives even with no readings. |
| Reset the incoming energy of a frame | At ligand x = −13 Å the query falls back to the full roster. The single miss has squared distance 169 Å². Starting at 1, its recorded next accumulator is 1. Starting at 0 with that same reading violates the miss branch of `Run`. |
| Discard the remaining frames | Two empty batches at indices 1 and 3 have the same flattened active keys as the first alone. `dropped_empty` proves the frame lists differ. |
| Prepend an invented contact | The empty ligand mask has no journal entries and no reference pairs. |

## Reproduction

At `cf6f500` the uncached AnTT report accepted 24 declarations in this
module and 1,593 across `roundoff`, with no holes or assumptions. The
native natural-number extension remains trusted. All six changes above
produced direct `TypeMismatch` diagnostics in their named declarations.
The three targeted test files passed 80 tests. This check covered the
new mutations only. Use `bash scripts/ci.sh proofs` for the full audit.

Run on the pinned Linux environment with the toolchain beside the checkout.

```sh
python3 -m scripts.gradient_binding --check
python3 -m pytest -q tests/test_cartesian_energy.py tests/test_proof_sites.py tests/test_gradient_binding.py
python3 - <<'PY'
from pathlib import Path
from scripts.proof_audit import MUTATIONS, audit, mutation

module = Path("roundoff/src/CartesianRosterBatch.antt").read_text()
print(audit("roundoff", "src")["declarations"])
cases = [row for row in MUTATIONS if row[0] == "roundoff" and row[2] in module]
assert len(cases) == 6
for case in cases:
    print(mutation(*case))
PY
```
