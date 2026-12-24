# RINGGATE01 strict ring area threshold

## Frozen scope

At baseline `380a3808`, [Ring::add_gradient](../physics/src/objective.rs)
returns zero for a computed area length strictly below binary64(1e−6).
Check this comparison after the ordered three-component dot product
and rounded square root. Keep the exact equality case distinct from
the open active branch of [RingPullback](../analysis/src/RingPullback.antt).

Use the real number represented by the actual threshold word. For
good binary64 area components with exact sum
of squares ≤ 1044484 Å⁴, target an absolute norm error at most 2⁻³⁸ Å²
plus √3 times the absolute upstream error in each component. Apply both
directions of the error bound. At a single observation use an explicit
bound on the area motion throughout a nonempty interval before claiming
a derivative for that interval.

Synthetic controls include the adjacent words, an equality, positive
and negative zero, an ordinary active vector and a near-threshold search
over the predecessor word with side component k·2⁻⁵⁰, k = 0,…,64. Compare
the real branch by exact rational squares. A rounded-up equality from
a strictly smaller true length would refute a margin-free implication.
No native build, docking run or CPU time attribution enters this test.

## From the area words to the active derivative

Let `w` be the three stored components of the oriented sum of cross
products. For a planar polygon this sum has magnitude twice the area.
[Geometry.length](../physics/src/geometry.rs) calls
[`dot3`](../physics/src/lib.rt) on two copies of `w`, then takes a
square root. [RingGate.Contract](../roundoff/src/RingGate.antt)
takes the two returned words `s,r` with the `same` postcondition of
`dot3` and the corresponding IEEE square root relation. The strict
comparison is modeled by `lt r minimum`. The host's wiring of the
operands, square root, literal and comparison are correspondence
conditions. The square root and comparison are host operations.

* `squares` proves finiteness and exact word equality for the ordered
  sum, with |s − q| ≤ 2⁻⁴⁹q + 2⁻⁹⁵ for q = Σᵢ real(wᵢ)². The inputs
  must be good binary64 words with q ≤ 1022². This sufficient domain
  comes from [Norm.norm_error](../roundoff/src/Norm.antt).
* `length_error` proves finiteness, exact correspondence of both
  returned words and |r − √q| ≤ 2⁻³⁸ Å². The bound allows zero,
  subnormal operands and underflow to zero.
* `transfer` takes a separate componentwise bound e on the difference
  between `w` and the real area vector A. With
  B = 2⁻³⁸ + √3 e, it proves |r − ‖A‖| ≤ B. Write
  T = 4722366482869645 · 2⁻⁷² Å² for the stored threshold.

| Sufficient condition | Consequence |
| --- | --- |
| ‖A‖ + B < T | The program skips. |
| T + B ≤ ‖A‖ | The program continues. |
| r + B < T | ‖A‖ < T. |
| T + B < r | T < ‖A‖. |

`interval` also takes a componentwise bound m on the motion of A from
the observation point throughout a domain. From r > T + B + √3 m,
it proves the center word proceeds and every **real** area in that
domain lies strictly above T. `active` instantiates this result on the
same five- or six-site `RingPullback.polygon` and calls
`RingPullback.active` on the same open interval containing the center.
It concludes that the derivative of the real logistic alignment energy
equals the work of the real site updates. The site velocities and a
nonzero centroid-to-target displacement throughout the interval remain
premises. The derivative at exact gate equality is outside this theorem.

The caller must supply e for the centroid, centered differences, cross
products and finite sum producing `w`, and m for the motion on that
interval. No neighboring word is certified without its own numerical
evidence. This result gives no binary64 error bound for the real energy
or site derivatives after the gate.

## Distinguishing examples

The AnTT witnesses `equality`, `rounded_up` and `both_sides` evaluate
the actual word relations. T is strictly below the exact decimal.
At (T,0,0) the word comparison continues. At zero it skips and at
(3,4,0) the computed length is five. In the 65-point Python sweep,
exact squared lengths lie below T² while the stored root equals T
for exactly k = 12,…,23. The theorem `rounded_up` checks k = 16.

The follow-up six-site construction uses L = predecessor(T),
u = (0,0,1), v = (2⁻⁴⁸,−L/4,0) and w = (v−u)/2, in cycle order
u,v,w,−u,−v,−w. All sites are distinct. The computed centroid is
zero and each prefix of the cross-product sum agrees with exact
rational arithmetic. The resulting area (L,2⁻⁴⁶,0) gives the k = 16
counterexample even with e = 0. This is a synthetic thin polygon,
with three collinear sites. The coordinate-to-area check is in Python.

Motion matters independently. A(t) = (2T(1+t),0,0) on (−1,1) passes
the center-only margin at zero and fails the gate at t = −3/4. For a
positive example restrict `RingPullback.shear` to (1/2,3/2), center 1.
Its real area (1,t,0) permits e = 0 for the supplied words (1,1,0)
and m = 1/2. The stored root of 2 exceeds T + 2⁻³⁸ + √3/2.
For unit amplitude, zero logistic slope, target zero and reference
normal (1,0,0), the real energy is 1/(2(1+t²)) with derivative −1/4
at 1. Substituting the target for the normal in the update gives zero.
These last two calculations explain the interval and normal controls.

## Targeted verification

From the project root with `pub mod RingGate` in `roundoff/src/Lib.antt`
and the pinned checker in `ANTT`, run

```sh
python3 -B -m pytest -q tests/test_ring_gate.py tests/test_skill_discovery.py
(cd roundoff && "$ANTT" check --no-cache -j 1 src/RingGate.antt)
```

The Linux run used Python 3.12.2 and checker SHA256
`13e259b0085c0d037f45a0a1cc2122ef4e95e095acb060257a605b43d1118254`.
The missing-module check failed initially. The original runs also
included the private skill-integrity tests. The first combined run had
23 passes and one test that expected a monomorphic declaration. After
checking the actual universe binders and adding the shear control, all
25 tests passed. The module check admitted 28 declarations, with zero
axioms, holes or rejections.

The targeted export enabled the 16 required roundoff modules and ran
`antt report --declared --no-cache -j 1 src`. It accepted 211 local
declarations and checked 232 modules including dependencies. The
project's native natural-number extension remains in the trust boundary.
Seven separate statement changes gave direct `TypeMismatch` diagnostics
with no dependency on unadmitted declarations. The controls include
skipping equality, keeping the predecessor within the error allowance,
asserting exact norm evaluation, dropping motion, reversing each of
the two strict witness inequalities and substituting the target point
for the normal. This run covers the dependency closure of RingGate.
