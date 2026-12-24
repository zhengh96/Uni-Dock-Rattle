# The local zero-tolerance ramp at trans

Verified Rattle CPU time share is **unmeasured**. This is a numerical
transfer result for [UDR-R1, R2](research-protocol.md) using the four
extracted [cut_ramp clauses](../roundoff/src/GradientNative.antt).
The controls are synthetic and informed by the exposed CUT01 failure.

## Physical reference and domain

Let the principal dihedral be φ in radians. Near trans the distance from
the minimum of the planar or threefold ramp is δ = π − |φ|. Write H for
the stored half-period, S for the stored share, and d for the represented
offset supplied to [cut_ramp](../physics/src/lib.rt). At zero tolerance
the local energy reference is S d / H. On the positive side of the
principal angle the rate with respect to φ is −S/H, and on the negative
side it is +S/H. At exact trans the implementation selects zero for both
outputs. For S > 0 this is a convention at a cusp.

The caller must establish that the local branch applies, that
`positive` describes the exact side and that `coplanar` identifies the
cut. The sign cannot be inferred from d. With A=(0,2,0), B=0, C=(1,0,0)
and D=(1,−2,z), the exact polar coordinates are x=−4 and y=2z. For
z=±2⁻¹⁰⁷⁴ the exact offset atan(|z|/2) is strictly below half the
smallest positive binary64 and rounds to +0 on either side.

## Machine-checked transfer

[CutRate.antt](../roundoff/src/CutRate.antt) uses finite binary64 H, S
and tolerance, with 1 ≤ H ≤ 7/4, 0 ≤ S ≤ 2²⁴ and tolerance equal in
value to zero, including −0. All error statements are absolute and use
the represented operands as exact rationals.

* `coplanar` recovers both +0 words directly from the native clauses.
* When `coplanar` is false, `directed` proves a finite rate with value
  ±RN(S/H), where RN rounds to nearest with ties to even. The error
  is bounded by 2⁻⁵³ S/H + 2⁻¹⁰⁷⁵ and by 2⁻²⁸. Every S > 0 gives the
  strict specified sign. `tiny` uses the smallest positive input step
  and the half-period cap. The bound on d is unnecessary for this rate.
* If d is also finite binary64 with 0 ≤ d ≤ H, `energy` proves a finite
  nonnegative energy within 2⁻²⁷ of S d / H. It bounds the product by
  29,360,128 before rounding. Division by H cannot amplify the first
  rounding error. The proof also accounts for the second rounding.

This gives no bound on d − δ, no proof of the upstream orientation
algorithm, no coverage for positive tolerance or the cosine penalty,
and no guarantee about production calls, Jacobian products or accumulated
gradients. At the base revision `e275870` the torsion caller still uses
`strain_ramp`. The extracted relation is a premise of this proof.

## Reproduction and negative controls

Use the [pinned toolchain](../versions.env). If this module has not yet
been registered, add `pub mod CutRate` beside the other module
declarations at the top of `roundoff/src/Lib.antt` in a disposable copy.

```sh
python3 -m pytest -q tests/test_cut_rate.py
cd roundoff
../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CutRate.antt
```

The configured native natural-number extension is trusted.
[Rational controls](../tests/test_cut_rate.py) test the mathematical
witnesses independently. Recheck each changed statement in a fresh copy
and require direct rejection at the named declaration.

| Target | False change | Counterexample |
| --- | --- | --- |
| `coplanar` | Return slope 1 | `zero_offset` has zero slope at exact trans. |
| `zero_offset` | Zero the positive-side slope | S=H=1 gives −1 even for d=+0. |
| `tiny` | Permit H=2 | The smallest share divided by 2 rounds to zero. |
| `directed` | Ignore the side | For H=1.5 and S=3, the two rates are −2 and +2. |
| `directed` | Require zero rounding error | H=7/4 and S=3/2 give a magnitude of 6/7 before rounding. |
| `energy` | Omit S | The `nonzero` control with negative zero tolerance gives 1 instead of 1/3. |
| `double_round` | Round the final quotient only | For m=2⁻¹⁰⁷⁴, S=3m, d=1/2, H=5/4 the product rounds to 2m and energy to 2m. Rounding once gives m. |
