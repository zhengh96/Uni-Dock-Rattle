# Torsion energies and Cartesian updates

[The objective](cartesian-objective.md) uses the same torsional profiles for
search and final scoring. The host [torsion loop](../physics/src/torsion.rs)
supplies a signed angle, a periodic fold and four rows of the Cartesian
Jacobian. A degenerate dihedral contributes nothing. There are two
piecewise profiles and one cosine profile.

## Native boundaries

* [strain_ramp](../physics/src/lib.rt) returns width, signed height,
  energy, angular derivative and the rounded half product. A nonpositive
  height gives two zeros. At or above the tip it returns the share and
  zero slope. An interior slope uses the sign of the folded displacement,
  the profile orientation and the stored width. The endpoint convention
  selects zero even if a real derivative does not exist.
* Each strain_write scales the derivative by the search coefficient
  before multiplying each Jacobian entry. It adds all three components
  to the incoming field of that atom. Both profiles and the cosine path
  share this update when gradients are requested.
* The loop sums contributions in penalty order with accumulate.
  strain_finish adds one weighted subtotal. The host rescorer applies
  its own weight once. The upstream CPU scorer at bd2c5a8 adds weighted
  terms individually. With prior 1, weight 1/2 and two terms of size
  2⁻⁵², the two individual additions both round away. The weighted
  subtotal changes the score by one ulp. No bitwise equivalence to
  the upstream order is claimed.

The [14 generated return equations](../roundoff/src/GradientNative.antt)
are checked against the exact function signatures and result paths.
They do not prove correct index selection, the dihedral and Jacobian,
period reduction, cosine or an entire finite trajectory.

## Two overflow failures

On an open ramp write s for the share, h for the height and w for the
width. In the first case, place four carbons at (0,1,0), (0,0,0), (1,0,0)
and (1,0.25,1). For kind 0, zero tolerance and the largest binary64
share, h is approximately atan(4). The intermediate s·h overflows even
though s·(h/w) fits. The original native probe exited 2 with a nonfinite
energy. The repaired search energy is 7.586640200892277e307 at weight 1/2.

Reordering every large product with h > 1 failed a second test. Let
B = 2¹⁰²³ and d = 2⁻⁵². A plateau contributes (1 − 7.5d)B before the
ramp with h = 1.25, w = 1.25 + 4d and s = (1 + 10d)B.
Multiplication first yields a term of (1 + 6d)B, division first gives
(1 + 7d)B. The latter sum reaches the overflow midpoint. The original
probe returned 8.988465674311578e307 after weighting. The broad guard
in 17f202e exited 2. This is why a single-term tolerance is insufficient.

The final guard uses s ≥ B and RN(RN(s/2)·h) ≥ B. RN denotes binary64
round to nearest with ties to even. Only this branch divides first.
A narrow width can still overflow the derivative. For example, s equal
to the largest number and w = 0.5 need a slope of twice that share on
an open planar ramp. A finite energy provides no guarantee on this slope
or a multi-term sum.

## What the checker proves

[StrainOverflow](../roundoff/src/StrainOverflow.antt) works on finite,
representable binary64 operands. Given a nonnegative share s, positive
represented h at most 7/4 and the fifth return equation, the actual pair
of comparisons is true if and only if the original rounded product is
positive infinity. The cap is inclusive. The argument uses the binary64
rounding grid and exact scaling by two. Even the smallest positive
subnormal h gives a normal half product when s ≥ B.

[StrainRamp.selected](../roundoff/src/StrainRamp.antt) consumes the
[generated contract](../roundoff/src/GradientNative.antt) from one call.
The half-period, tolerance, share and returned height must be finite
representable words. The tolerance lies between zero and the stored
half-period, which is at most 7/4. The share is nonnegative. On the
open ramp 0 < h < w, the proof obtains the width bound from the rounded
subtraction. It identifies the overflow decision and both energy
expressions. Every finite original product retains its multiplication
then division order.

When the original product overflows, `safe` proves the returned energy
finite. Its absolute error relative to the exact s·(h/w) on the same
represented lengths is at most

$
s(2^{-53}+2^{-1075}) + 2^{-53}s + 2^{-1075}.
$

The first parenthesis covers division and the last two terms cover
multiplication. Monotonicity keeps the rounded ratio in [0,1]. No
finiteness of either the recomputed energy or the incoming gradient
is assumed to derive this local bound.

`midpoint` checks all premises including five postconditions at the
stored half-period π/2, zero tolerance, h = RN(4/3), s = 3·2¹⁰²²,
positive planar displacement. The real product is 2¹⁰²⁴ − 2⁹⁷⁰.
Decrementing h by one binary64 step makes the product finite and
rejects this witness. This is a kernel input. Reachability from the
host dihedral, ordinary-path error, derivative error and a bound on
the final total remain open.

## Gradient writes and subtotal

[StrainFields](../roundoff/src/StrainFields.antt) carries a real target and
an absolute error for each stored word. For a product of stored values a
and b, let A and B be their reference values with errors e and f.
The new target is A·B. The bound adds

$
|a|f + e|B| + 2^{-53}|ab| + 2^{-1075}.
$

This follows by splitting ab − AB as a(b − B) + (a − A)B before
charging one binary64 multiplication. The operand product magnitude
must be at most 2¹⁰²⁰. Each accumulation also needs the incoming
magnitude bound plus the stored addend magnitude at most 2¹⁰²⁰.
The 2¹⁰²⁰ ceiling excludes every active overflow recovery in `StrainRamp.safe`.
The unscaled product rounds to infinity and the width is at most 7/4,
so even after division and rounding the recovered term exceeds 2¹⁰²³.
The local finite-energy result does not extend the bounded fold to those rows.

* `write` uses all seven strain_write clauses. The same rounded factor
  scales three Jacobian entries, then each result updates its matching
  incoming component. If the first product rounds to zero, its error
  can still be amplified. For weight 1/2, rate 2⁻¹⁰⁷⁴ and Jacobian
  2⁴⁰ the stored increment is zero while the exact increment is 2⁻¹⁰³⁵.
  This is an arithmetic witness. No claim of an attainable dihedral
  with that Jacobian is required.
* `finish` obtains a zero-initialized subtotal and its uncertainty from
  the [ordered fold](../roundoff/src/CartesianEnergy.antt), uses the
  returned weighted term and adds it once to the prior score. An
  inactive row must keep the incoming subtotal.

The real reference and error for each contribution, rate and Jacobian
must be supplied. These proofs still require the host to present the
right ordered rows and indices, including the updated value for any
repeated atom. They do not derive the upstream estimates for every
torsional profile or justify a change in summation order.

## Joint energy and force histories

[StrainRows.finish](../roundoff/src/StrainRows.antt) covers the gradient
path with a nonzero torsion weight and an existing score and field.
The list represents the outcomes of the dihedral calls. A skipped row
consumes no score or gradient operation. An active row supplies one
energy, one rate and four sites, each with its index and three Jacobian
entries. The receipt requires one addition to the running subtotal and
four native writes in site order. The next row reads the resulting state.

For a coordinate of a given atom, filter the active sites by that atom's
index without sorting. Starting with its incoming gradient, each retained
site adds RN(RN(weight × rate) × Jacobian), rounding the sum each time.
The reference list uses the input quantities alone.
[StrainSweep.ordered](../roundoff/src/StrainSweep.antt) proves this
history identity at every index and propagates the absolute error
through the same sequence. Indices with no writes retain their original
word and bound. The score uses the same rows, a zero-initialized left
fold, one multiplication and one addition to the incoming score.
The product and accumulation preconditions above apply at every step.

This statement is conditional on native call receipts, bounds and the
supplied dihedral outcomes. An arbitrary row can still be called skipped
in this model. It does not derive the degeneracy guard, atom bounds,
indices, energy, derivative or Jacobian from the input coordinates, or
prove that a host loop produced these receipts. Equal final words cannot
distinguish every missing zero write.

## Reproduction and limits

Run `scripts/ci.sh development`, `scripts/ci.sh proofs` and the
[release driver](../scripts/native_pair.py). For the [isolated panel](../bench/strain_panel.py)
run `python3 -B -m bench.strain_panel /path/to/enum_probe`.
The 16 single-term cases compare energy and all 12 gradient components,
including mirrors and cusp conventions. A separate two-row case checks
the exact weighted energy word. These are development tests. They do not
measure prevalence, performance or docking quality.

At 2a4fcfb, pinned compiler 3237c149 with verified, reused dependencies
passed the native physics, enum_probe and dock actions. The probe digest
was `079eb9b47451842cd9f4c5efdbbaf44b8de3d2a17440b20c467afcb6a5fd32f1`
and dock was `496539f0091c0f816cb4b8df0465f128e91f88b76964cd3dbc468365f93999b8`.
All 208 fields met the tolerance and the two-row energy matched exactly.
Default and inner-wall responses for 1G9V, 1S19 and 2BSM matched the
73af660 control byte for byte. This comparison does not show that a
particular penalty ran during those searches. The synthetic RD3 panel
exercises the path explicitly. CPU time coverage is unmeasured.
Controlled records UDR-20261221-STRAIN01 through STRAIN04 retain the
two failures, unsuccessful four-word proof attempts, build and replays.

## Shared-site diagnostics

The same 2a4fcfb probe, checked against its digest, ran three more
synthetic cases. Two mirrored ends share the first three atoms. A
collinear end between them is skipped. The largest absolute difference
over the energy and 18 gradient components was 2.78e−17 using separate
analytic four-site references. Both active terms affect the shared field.
The case distinguishes losing either contribution, but two terms from
zero cannot distinguish the two orders.

For the order check, keep the central axis from (0,0,0) to (1,0,0)
and the first atom at (0,1,0). Use three cosine penalties with end
atoms (1,0,1), (1,0,2) and (1,0,−1), with shares 2⁵⁵, 4 and 2⁵⁵.
The second atom has unit z Jacobian and the signed quarter turns
give z increments 2⁵³, 1 and −2⁵³. Ties to even lose the unit
increment. Swapping the last two penalties saves it. The probe
returned the predicted words +0 and 1. Only this component has an
exact-word requirement in these two tests. The extreme shares probe
rounding. They provide no evidence about the frequency on real inputs.

Controlled records UDR-20261221-STRAIN11 through STRAIN13 preserve the
initial failures, no-cache checks, six write and eight row mutations,
test results and native panel outputs. Direct type mismatches show the
proofs are sensitive to the changes. They do not prove every modified
statement false. CPU share for this executable remains unmeasured.
