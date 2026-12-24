# UDR-FOLD01 · a corrected angle can reverse a correct Cartesian gradient

**Reject both angle-only changes for unconditional use.** One loses
six nonzero derivatives per piecewise profile. The other introduces a
reversal on a geometry where the original kind 1 derivative was correct.
These are exposed synthetic CUT01 cases. No engine, compiler, trajectory
or timing code changed.

## A counterexample using only three inputs

Use A = (0, 1+d, s), B = 0, C = (1, 0, 0), D = (1, −1, s(−1+t)).
In the plane perpendicular to BC the exact signed determinant is
`y = s(t − d + dt)`. For d = 2⁻⁵² and t = 2⁻⁵³, it is
`s(−2⁻⁵³ + 2⁻¹⁰⁵)`. Reflecting s from +1 to −1 reverses that sign.
With d = t = 0 the determinant vanishes. **All three reconstruct
the same binary64 atan2 operands (y, x) = (+0, −2).** The corresponding
angular rates at zero tolerance must be positive, negative and zero
respectively for both piecewise kinds. Even both rounded argument
words cannot distinguish the cases. At the exact cut the convention
selects zero even where a derivative does not exist.

With s = +1, unit share and kind 1, the real D.z component at search
weight ½ is about −0.23873241463784306. The archived observer gave
−0.2387324146378431. Taking the small distance from the stored π word
gives zero. Restoring the low word of π instead gives
**+0.2387324146378431**. Either intervention loses a correct sign here.
The D.z Jacobian is −1/(1+D.z²), so the field sign is opposite to
the angular rate.

## Two references

In radians, let p be the binary64 value of π and τ the represented
tolerance. For a given exact binary64 angle φ use the real signed
offset z = sign(φ)(π − |φ|). For geometry use
z = sign(y) atan(|y|/(−x)), with x < 0 and exact x and y from the
stored points. Locally |z| ≤ 1, within both half-periods. Put
H = π/(2 + kind) and W = H − τ. At |z| ≤ τ, select zero energy
and rate. Otherwise the unit-share energy is (|z| − τ)/W and the
angular rate is −sign(z)/W.

The [checker](../bench/fold_check.py) encloses π with
16 atan(1/5) − 4 atan(1/239) and uses adjacent alternating rational
partial sums for each arctangent. It rejects unresolved branches
and unequal rounded endpoints of a real energy or rate enclosure.
The Cartesian comparison applies the weight and represented Jacobian
after rounding the rate. It checks one field component. Kind 2 uses a
separate floating trigonometric control.

The original model follows [potential](../physics/src/torsion.rs) and
[strain_ramp](../physics/src/lib.rt), including ties away from zero.
For the two local alternatives compute Δ = p − |φ|. The centered
model uses Δ directly. The split model adds
`0x1.1a62633145c07p-53`, the rounded real difference π − p.
Both evaluate height |Δ| − τ before applying the stored width and
the same flat and saturated conventions. Neither changes the
tolerance. Candidate fields use the reconstructed host atan2, never
an observed intermediate φ.

### On the ten geometries per profile

| Kind | Model | Correct sign including zeros | Missing slope | Reversed | Nonzero at tip |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | Original | 4 | 6 | 0 | 0 |
| 0 | Centered | 4 | 6 | 0 | 0 |
| 0 | Split | 7 | 0 | 1 | 2 |
| 1 | Original | 3 | 0 | 5 | 2 |
| 1 | Centered | 4 | 6 | 0 | 0 |
| 1 | Split | 7 | 0 | 1 | 2 |

All energy deviations were below CUT01's absolute 10⁻¹² alarm. All
piecewise sign mismatches exceeded it for D.z. The unfolded cosine
control had one reversed and two spurious signs, with maximum absolute
D.z deviation below 3 × 10⁻¹⁷. Original reconstructed energy and D.z
matched all 30 native observations numerically, ignoring signed zero.
This checks consistency without identifying unobserved intermediate
words. The archived summary supplies no observations for either change.

### On supplied binary64 angles

Each profile has 74 principal-range angle and tolerance pairs and
16 additional stress pairs just outside the principal range. Counts
below exclude the latter. They describe a deliberately concentrated
grid, with both signs and the largest admitted tolerance.

| Kind | Model | Correct sign | Missing slope | Reversed |
| --- | --- | ---: | ---: | ---: |
| 0 | Original or centered, each | 42 | 32 | 0 |
| 0 | Split | 70 | 4 | 0 |
| 1 | Original | 32 | 38 | 4 |
| 1 | Centered | 42 | 32 | 0 |
| 1 | Split | 70 | 4 | 0 |

For φ = p − ¼ and τ = `0x1.0000000000002p-2`, the true excess
π − φ − τ is strictly positive. Even the split model rounds the
distance to τ before subtracting it. Kind 1 gives zero instead of a
rate near −1.2543942194742. A small energy error does not bound a
slope across a breakpoint.

## Decision rule for a future implementation

An additional post hoc check expands the real offset interval for φ
by a supplied circular angle error E in both directions. In the local
domain, choose a negative rate only if the whole interval is above τ,
a positive rate only if it is below −τ, and zero only if it lies inside
[−τ, τ]. Otherwise the branch is unresolved. E is an error bound,
never an additional tolerance. Even a half-ulp ball at p contains both
smooth sides and the exact cut. No general half-ulp atan2 guarantee is
assumed.

For these inputs only, the checker derives E retrospectively from the
two independent enclosures and rounds its upper bound outward. This
resolves seven of ten angular signs per piecewise profile. The s = +1
collision and two exact tips remain unresolved. A production guard
needs an independently justified bound on the complete coordinate
to angle path. On unresolved cases recover the determinant sign from
the input geometry with a certified filter and exact fallback. Treat
exact zero separately. Enclose the small offset against τ before
rounding the distance. Recheck all gradient components, the degeneracy
guard, both signs and all three profiles in a new native trial.

## Reproduction

The [plan](fold-check-plan.md) at 13a2709 followed the known CUT01
construction at eebe0ed. The supplied summary in d03ba17 format has SHA-256
`a6edcb26f71b9614f7e66a5c38f99a24836d87384839b262b82530b0efa6435b`.
The checker pins those bytes and the observer ID. It relies on CUT01
for the executable and raw request audit. From 9d147b4, with a fresh
output path, run on Linux with Python 3.12.

```sh
python3 -B -m pytest -q tests/test_fold_check.py
python3 -B -m bench.fold_check "$CUT01/panel/summary.json" "$NEW_JSON"
```

All 22 synthetic checks passed on one CPU. The detailed output digest
was `ddc33259cf0b9ff58bbedaed1bde1fc3e3bdd8bf15ce8e6bd01d23ace156741a`.
Removing the added error and guard fields reproduced every value
from the initial comparison at fd2a521. Verified CPU share was
unmeasured. The exercise establishes no new native proof, speed gain
or estimate of incidence on real molecules.
