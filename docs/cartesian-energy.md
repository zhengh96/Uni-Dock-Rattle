# Cartesian contact traversal and energy error

The theorem `CartesianTraversal.traversal` covers one ordered batch with an
incoming floating state. Apply it to a receptor row or to the internal
pair list. Wall updates occur between receptor rows in the implementation.

## Statement and hypotheses

Fix the list of prepared pairs before supplying any outcomes. Every occurrence
has its own dependent journal slot for the displacement, skip or pair result
and outgoing state. Repeated entries remain distinct by position.
`Run` requires that each step uses the previous state, the extracted Rattle
postconditions for the actual arguments, and the specified decision. A miss
must leave the accumulator word unchanged. An active entry must contain a
surface and the appropriate inter or intra result, with its energy field
passed to the extracted `accumulate` postcondition.

* `strict_decision` links the fast separation tests and the fixed carry
  expansion on the six input words to exact squared distance less than 64.
  Equality is excluded. Coordinate bounds and finite words are required.
* `all_positions`, `full_length` and `derive` preserve the entire prepared
  sequence and its active subsequence in order. The additions use exactly
  the returned energy fields. The reference sum and local costs are derived
  from the inputs and results.
* The local absolute allowances are 2⁻³⁰ for an external contact and 2⁻³³
  for an internal one. They refer to real energy formulas at the represented
  gap, radius and angular weight. See `Inputs`, `Run` and `CartesianPairs`
  for radius, charge, weight and exponential accuracy premises.
* Given a magnitude bound m on the current floating state and an active
  operand x, the next rounding cost is 2⁻⁵³(m + |x|) + 2⁻¹⁰⁷⁵. Add this
  cost to m + |x| for the next magnitude, and to the prior error plus
  the local allowance for the next error. `Fits` excludes overflow at
  each addition. A miss pays nothing. `CartesianEnergy.sweep` proves
  the resulting state invariant and equality to the sequential fold.

## Evidence boundary

This is conditional on the prepared list and typed calls. The theorem
does not yet derive that list from a molecule, enforce uniqueness of
the input indices, or establish correspondence to an executing host loop.
The word expansion uses the mathematical carry model. Concrete buffer
accesses, integer safety and code generation still need separate evidence.
Surface and direction errors relative to ideal coordinates, non-pair terms,
gradient writes and subsequent optimization remain separate obligations.

With the pinned toolchain in the sibling toolchain directory run

```sh
python -m scripts.gradient_binding --check
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt check --no-cache src/CartesianTraversal.antt)
python -m pytest -q tests/test_cartesian_energy.py tests/test_gradient_binding.py tests/test_proof_sites.py
python -m scripts.proof_audit
```

The audit mutates positional coverage, tie handling, word selection, field
order, the accumulator and the error budget. Rejection of a tighter bound
establishes a dependency of the certificate. It does not establish sharpness.
