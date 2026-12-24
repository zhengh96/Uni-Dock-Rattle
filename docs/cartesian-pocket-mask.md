# Closed receptor planes and original atom positions

The receptor filter in [input.rs](../physics/src/input.rs) walks the
original atom order once. A nonzero kind is retained if each coordinate
in Å lies in the closed interval
`[fl(low - 8), fl(high + 8)]`, where `fl` is binary64 rounding.
The subsequent pair cutoff uses a strict distance test.

[Pocket::contains_receptor](../physics/src/score.rs) calls
[`pocket_axis`](../physics/src/lib.rt) in x, y, z order, stopping at the
first false result. The function has a total boolean postcondition.
[`GradientNative`](../roundoff/src/GradientNative.antt) contains the
contract extracted by `python3 -m scripts.gradient_binding`.

## Proof interface

[`CartesianPocketMask`](../roundoff/src/CartesianPocketMask.antt) uses
the stored grid origin and endpoint as its independent reference.

* `pocket_closed` proves both directions of the comparison with the exact
  rational values of the rounded planes and coordinate when all three
  are finite. The binary64 contract itself requires no finiteness
  assumption. A comparison with NaN returns false.
* `point_bound` consumes the boolean results of each reached axis.
  `Calls m p i kinds rs` requires the extracted contracts only for
  nonzero kinds and only until the first false axis. The unused answers
  may be arbitrary. Both lists represent the unobserved bit for kind
  zero as false.
* `bound m p i kinds rs calls` equates the list from those results with
  `atoms m p i kinds`. Every position advances the receptor index, even
  when excluded. `roster_bound m p kinds rs calls` then equates the heavy
  roster with the original indices selected by the reference mask
  starting at zero. Distinct indices with equal coordinates remain
  distinct. This roster can be supplied to the ordered grid proof.

The host must provide the actual atom kinds in order, their correspondence
to `m.receptor`, the pocket words and the link from execution to `rs`.
The proof does not verify array reads, vector allocation, the Rust loops
or equality with intervals formed without rounding. The changed executable's
verified CPU share is **unmeasured**.

## Failure cases and reproduction

With low 8 and high 9, coordinates 0 and 17 must both pass. Replacing
either comparison by a strict inequality fails one of those points.
With low 2⁻⁵¹, high 8 and x = −8, the lower plane rounds to −8,
but x + 8 is zero. `moved_padding` checks the difference. The expression
`low <= x + 8` also admits the smallest negative subnormal when low is 8.

For a [0,1]³ pocket, (0,0,10) rejects on z. Reusing y incorrectly accepts
it. For two successive positions (0,0,0) and (0,0,10), reading the next
position's coordinates excludes the first. With kind 1 at the origin,
skipping kind 1 loses the atom, and numbering from one yields index 1
in place of 0. These witnesses exercise the targeted variants in
[`proof_audit.py`](../scripts/proof_audit.py).

Run from the project root on Linux with the pinned toolchain.

```sh
python3 -m scripts.gradient_binding --check
python3 tests/switch_operators/check.py
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CartesianPocketMask.antt)
python3 -m pytest -q tests/test_cartesian_energy.py tests/test_gradient_binding.py tests/test_proof_sites.py
```

The switch check uses a hand-written operator trace. The development
gate runs the Rust preview, including `pocket_` tests in
[derivatives.rs](../bench/derivatives.rs). Run `bash scripts/ci.sh proofs`
for the full mutation audit and `bash scripts/ci.sh rattle` for native
verification with `pocket_lower_open`, `pocket_upper_open` and
`pocket_reassociate`.
