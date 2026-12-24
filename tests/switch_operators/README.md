# Surface gap, descending switch and pocket membership

Run from the repository root with the pinned toolchain in `../toolchain`.

```sh
mkdir -p build
python3 tests/switch_operators/check.py > build/switch-operators.json
```

The test reuses the repulsion test's isolated project. It imports the
physics specification and proof rules unchanged. It requires a fresh AnTT
kernel check with the native `nat`, `char` and `string` extensions.

`pocket_axis` supplies the lower difference and the two possible paths
of the short-circuit comparison. Only a successful first comparison
needs the upper sum and its comparison. This is a hand-written operator
trace. The production build checks the emitted obligations separately.

The Rust dialect enables checked operators. For binary64 subtraction
and division, Rattle emits two rounding casts, an operation on
`MaybeNan<f64>` and `ChooseBits`. See `compiler/elaborate/src/walk/operations.rt`
and `compiler/elaborate/src/emit/arithmetic.rt`. The prover exposes the
converted operands and the equation on the canonical result in
`compiler/proving/proof-terms/src/operators.rt`. The test uses that
equation directly. `lowered` checks its definitional equality to the
core subtraction and division contracts. The type checker reads `-1.0`
as a signed literal in `compiler/typeck/src/checker/operators.rt`.

The three goals call the tactic sequence in
`compiler/proving/prover/src/generated/tactics.rt` with the rulesets
for the two root functions. The trace retains both ordered comparisons
even when an operand is NaN. At coincident bounds the first arm wins.
For a NaN argument and bounds 0 and 1 both comparisons are false and the
computed slope is −1. No bound ordering or finiteness premise is added.

To reproduce the rejection controls in a disposable test copy, reverse
the two inputs of `Difference` in `surface_gap`, use `x − lo` for
`Interior.left` and use +1 for `Interior.derivative`. The checker must
reject the gap, switch value and slope goals respectively.

These handwritten goals test operator reasoning. They do not run the
Rattle frontend, check its generated goal records or establish a real
error bound. Native verification and scientific error analysis remain
separate checks.
