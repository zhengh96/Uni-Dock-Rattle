# Repulsion and the Gaussian handoff

Use the pinned toolchain in `../toolchain` from the repository root.

```sh
mkdir -p build
ANTT=../toolchain/rattle/build/cargo/release/antt \
    python3 tests/repulsion_operators/check.py > build/repulsion-operators.json
```

The runner stages both crates' proof files and the existing Gaussian trace
verbatim. It imports the actual specifications and core library, runs AnTT
with its cache disabled, and requires kernel checks throughout. The typing
and generated prelude imports use native `nat`, `char` and `string`.

## What the proof checks

* Scalar comparisons are built in. See `compare_now` in Rattle's
  `compiler/typeck/src/checker/operators/comparisons.rt` and
  `Compared` in `logic/typing/src/Scalars.antt`. For binary64 the
  branch records the Boolean result of IEEE `le`. The false arm includes
  NaN. Replacing that fact with a strict positive distance would exclude
  valid executions.
* `Trace` includes the selected arm, four `IsProduct` and two `IsSum`
  contracts. The imported `Number` pairs each float with
  `InRange (floats (plain binary64))`. The `rounded_same` lemma uses
  this type fact to relate the rounded operands to the specification.
  The three postconditions use the compiler's tactic sequence in
  `compiler/proving/prover/src/generated/tactics.rt`, with the
  shared ruleset from `physics/proofs/Operators.antt`.
* `Pair` composes the Gaussian and repulsion proofs. The shared distance
  and Gaussian outputs 6 and 7 are inputs to the second trace. The
  eight Gaussian and three repulsion clauses retain both `Near64`
  premises on actual exponential results.
* `signed_zero` distinguishes `<=` from `<` for distance and incoming
  slope both −0 with weight 1. The former returns slope −0, the latter
  +0. `negative` and `nan_else` instantiate both branches. `wrong_inputs`
  distinguishes a swapped energy input and a missing factor of two.

For a rejection check in a disposable copy, change both `Compared le`
occurrences in `Choice` to `Compared lt`. The unchanged `gap_branch`
must fail with `NoProofFound`. Independently, change the `Pair` parameter
to `r : Trace g.d w g.s g.e`. Applying the unchanged `Repulsion` proof
must fail with `TypeMismatch`.

These are handwritten operator traces. The check does not extract goals
from `.rt` files or validate the compiled executable. A native Rattle
verdict must still establish that the generated obligations follow from the
actual program. Real-valued error and finiteness require separate proofs.
