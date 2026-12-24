# PEAK03 · Four-site gradient updates

The [finite-quotient counterexample](peak-lever-plan.md) reaches a
Cartesian overflow. A finite rate alone cannot justify replacing the
historical zero-rate update. Even a finite Cartesian increment can
overflow when added to the incoming field.

## What is checked

[`PeakCommit.four`](../roundoff/src/PeakCommit.antt) models one
[`try_correction` call and its caller](../physics/src/torsion.rs) after a
rate has been restored and a gradient buffer selected. Its inputs are the
weight, restored rate, field, four distinct indices, one Jacobian return
tuple, trial receipts and replay receipts. The site order is Jacobian
slots 5, 8, 9 and 6. The field can already contain writes from earlier
rows. Only the four indices within this row must differ.

`Run` requires the seven generated `N.strain_write` clauses on each
trial receipt. Every trial reads the original buffer. The trace ends
at the first nonfinite triplet or after all four sites. A failed attempt
requires four ordered replay receipts at +0 from the buffer returned
by the attempt. A successful one requires an empty replay trace.

For each site and axis, `complete` checks finiteness of
`RN(old + RN(RN(weight × rate) × jacobian))` with binary64 operations.
It uses the input field and operands only, including at sites without
trial receipts after an early failure. From `Run` and distinct indices,
`four` proves the following disjunction.

* All twelve predictions are finite. The tentative writes commit and
  satisfy the same sequential read/write contracts at the restored rate.
* At least one prediction is nonfinite. The attempt returns the original
  field. The final field is the full sequential update from that field
  with rate +0. The call still performs all twelve additions.

Both branches give exact field equality to the ordered stores from
the selected receipts. `History` also reconstructs each output from
the input word and the selected rounded increments for its index.
This independent comparison uses `Physics.same`, which preserves zero
signs and canonicalizes NaNs. With duplicate indices, old value 1 and
successive increments 2 and 4, reads from a single snapshot give 5 at
the last store while sequential reads give 7. The
[input reader](../physics/src/input.rs) rejects repeated indices.

## Witnesses and replay

`late_failure` and `neighbor` supply explicit contracts for the whole
row. At weight 1/2 and rate 2¹⁰²⁰ the last z increment is 2¹⁰²³.
With incoming z equal to 2¹⁰²³ the last addition yields +∞ after
eleven finite outputs. The first x started at −0 and ends at +0 under
replay. Skipping replay would preserve −0. Changing just the last
incoming z to +0 commits all four sites, with different middle x
increments to distinguish their order. These are synthetic operands
at the write interface.

The [development test](../tests/test_peak_commit.py) substitutes one
angle and a synthetic Jacobian for geometry. It compiles the production
host loop and the bodies of the Rattle arithmetic functions with
`rustc`, logging the actual write arguments. It compares their binary64
words, the unweighted energy subtotal and the complete output field,
including an unrelated site. Fourteen cases cover a safe row, overflow
of each individual product and failure at the last addition. Copies
with a missing z check, an early partial store, omitted replay or replay
at the corrected rate each failed the call-trace assertion.

Run with the project toolchain after importing `pub mod PeakCommit` in
`roundoff/src/Lib.antt`. The focused run used a private export for this
import and mutation registration.

```sh
python3 -B -m pytest -q tests/test_peak_commit.py
(cd roundoff && "$ANTT" report --no-cache src/PeakCommit.antt)
```

The focused report accepted 51 declarations without holes. Nine
controls gave direct `TypeMismatch` errors on the selected declarations.
They remove the z check, expose partial writes, swap either selected
history's rate, reverse the middle Jacobian slots, preserve −0 after
replay, claim a finite last addition, reject the safe neighbor or
omit the weight. Dropping z also produced `BoundaryMismatch` at
`decision`. That diagnostic is outside the project allowlist. The
focused audit used the independently rejected
`late_failure` witness.

## Scope

The theorem models host control flow. Its application requires the
actual receipt order, the correct input field, in-bounds indices and
the shared Jacobian, weight and restored rate. It does not verify Rust
or its compiler, recover the rate from the angle, establish a physical
Jacobian, or bound the error of choosing zero. The fallback reproduces
the original saturated update. There is no general finiteness claim
for arbitrary fallback inputs, future rows or the full search. These
checks add no native CPU attribution or docking-quality measurement.
