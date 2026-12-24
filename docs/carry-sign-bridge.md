# UDR-CARRYSIGN01 · From the signed carry to the strict contact predicate

Verified CPU share is unmeasured. On `ddbe1cf3` the Rattle
`negative_bins` postcondition compares the zero-seeded carry with zero.
The previous proof of the 8 Å predicate instead uses a proposition on
the parts of an integer. Check the two for every list, including an
empty list and signed cancellation. Preserve the current hypotheses
and proof of `CartesianTraversal.strict_decision`.

Require the actual branch model to use the two edge flags, the finite
check and a sign receipt only on fallback. Tie the supplied coefficients
to the same prepared coordinates. A Boolean equal to the exact test is
never an input. Exercise a one-bit negative residue and exact zero in
radix 2²⁶, then a point strictly inside and another on the 8 Å boundary
despite identical represented squared distances. Check negative controls
for the sign, dropped carry, swapped operands and cutoff branch. Use
fresh targeted AnTT reports. A failed parse, omitted declaration or
resource failure cannot establish a semantic rejection.

## Checked statements

For arbitrary mathematical integers, `Carry.sweep_pass` relates the two
folds even on a suffix with a nonzero initial carry. The recurrence
divides by 2²⁶ with floor rounding. For a zero seed, `negative_bit`
is a Boolean equality with the comparison used by `ClosedFilterOrder`.
`negative_iff` proves both implications between the postcondition
`Contact.negative xs ≡ true` and `Neg (pass (pos 0) xs)`.

In `CartesianTraversal`, `Gate` requires the two returns of
`physics/src/lib.rt::contact_edges` for the supplied squared distance.
A call to `kernel/src/lib.rt::negative_bins` is required exactly when
both flags are false and the distance is finite. The receipt pairs the
actual ordered input bins with the sign bit. Its input must equal the
binary64 expansion of the same six coordinate words and its output
must meet the sign postcondition on that input. Either fast branch
requires an absent sign receipt. This follows the short circuit in
`physics/src/cutoff.rs::inside`.

With the existing `Coordinates` and `Displaced` premises, `carry_hit`
derives finiteness and relates the branch result to `Hit` in both
directions. `carry_strict` composes this result with `strict_decision`.
The point passes exactly when the rational squared distance between
the represented inputs is strictly below 64 Å². `modeled_strict`
constructs the model calls from the specifications and requires only
those original two premises. Each coordinate must be a good binary64
word with absolute value at most 16384 Å. The four displacement
postconditions refer to these same coordinates.

## Boundary and adversarial checks

* `borrow_cases` tests the empty input, −1 followed by a zero, and
  cancellation of a high digit −1 by each of 2²⁶−1 and 2²⁶.
* `carry_boundary` uses (2⁻¹⁰⁷⁴, 8, 0) and (0, 8, 0) against (8, 8, 0).
  Both computed displacements are (−8, 0, 0) with squared distance 64.
  The first passes and exact equality fails. The proof constructs both
  displacement tuples and sign receipts by reduction.
* `carry_shortcuts` exercises squared distances 0 and 256, rejects
  an extra fast-path call and rules out an absent fallback receipt.

For a fresh targeted replay use the pinned project toolchain from
`roundoff/` and retain the exit codes and reports.

```sh
"$ANTT" report --no-cache --no-advice src/Carry.antt > carry.json
"$ANTT" report --no-cache --no-advice src/CartesianTraversal.antt > traversal2.json
```

The two reports admitted 15 and 64 local declarations respectively,
with zero holes and zero cache reuse. Their 50 and 271 imported
modules were checked afresh. The trust reports list only the project's
native natural-number operations as an extension, with no assumptions.
The reports' `trust.clean` flags are false. The two initial tests failed
on missing bridge declarations. After implementation, six independent
changes each gave a direct `TypeMismatch` with no unadmitted dependency
at the named declaration.

| Declaration | Change |
| --- | --- |
| `sweep_pass` | Zero the incoming carry, even on the empty suffix |
| `negative_bit` | Reverse the comparison |
| `borrow_cases` | Accept exact cancellation as negative |
| `decision_bit` | Remove the check that the observed bins match the operands |
| `carry_hit` | Exchange the right-hand y and z coordinates |
| `carry_shortcuts` | Allow any receipt on a fast branch |

## Scope

These are conditional theorems and closed mathematical examples. A host
execution still needs evidence that its buffers contain the stated bins,
that it makes the indicated calls on those inputs, and that the compiled
code implements the contracts. The integer identity has no machine
range premise. Actual calls use signed 64-bit bins with a widened
128-bit intermediate. This replay checks neither code generation nor
the 3.5 Å inner filter or the separate RMSD accumulation. It gives no
new measurements of CPU time, pose quality or screening quality.
