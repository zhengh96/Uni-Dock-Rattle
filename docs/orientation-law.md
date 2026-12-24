# Which side of a signed dihedral?

Verified Rattle CPU time share is **unmeasured**. This part of
[UDR-R1, question R2](research-protocol.md) concerns the exact real
reference for a known numerical failure. The controls are synthetic
examples selected after seeing that failure.

## Four positions determine the sign

Use the atom order in [torsion.rs](../physics/src/torsion.rs). For real
positions A, B, C and D in Å, set u = B − A, v = C − B, w = D − C,
a = u × v and b = v × w. Write [P,Q,R] for (P × Q) · R.
[OrientationLaw](../roundoff/src/OrientationLaw.antt) proves

$$
\begin{aligned}
[A,D,C]+[B,C,D]+[A,B,D]+[A,C,B]
  &= [A-B,D-C,C-B] = [u,v,w] = T,\\
(a\times b)\cdot v &= (v\cdot v) T.
\end{aligned}
$$

`expansion` and `rooted` share the middle expression. `projected`
uses [the existing parallel identity](../roundoff/src/DihedralDifferentialPlane.antt).
All three hold even for coincident points. T has units Å³. For |v| > 0,
`signed_rise` identifies the exact second polar coordinate
y = ((a × b) · v)/|v| = |v| T. Both y and x = a · b have units Å⁴.

The sign comparison `Same` proves each of negative, positive and zero
in both directions. It never needs a decidable comparison of arbitrary
real numbers.

* `radius2` proves x² + y² = |a|² |b|². With both normals and the axis
  nonzero, `normalized` proves the sign of y/√(x² + y²) equals the sign
  of T, including on the negative real axis.
* On the domain x + √(x² + y²) > 0 of the real library's `atan2(y,x)`,
  `sine` proves the same statement for the actual sine of the angle.
  `away` obtains that domain from strict separation of T from zero and
  a positive axis length. `sine_path` applies the result directly to
  [the angle path](../roundoff/src/DihedralDifferentialPath.antt) with
  its regular-axis and admissibility conditions. All four positions
  use the same path parameter and domain witness.
* On x < 0, y = 0, `on_cut` proves T = sin(π) = sin(−π) = 0.
  This gives no choice between the two endpoints and no derivative there.
  An undefined plane can also give T = 0.

## Checks and limits

Run the following in a checkout with the [pinned toolchain](../versions.env).
The module needs `pub mod OrientationLaw` among the header declarations
of `roundoff/src/Lib.antt`. For a standalone review this line can be
added to a disposable copy before checking.

```sh
python3 -m pytest -q tests/test_orientation_law.py
cd roundoff
../../toolchain/rattle/build/cargo/release/antt report --no-cache src/OrientationLaw.antt
```

[The controls](../tests/test_orientation_law.py) compare exact cofactor
expansion with directed differences and normal products. Each mutation
below changes one theorem statement in a fresh copy of the module.
Require direct rejection at that declaration, independent of any failed
dependency.

| Target | False statement | Witness |
| --- | --- | --- |
| `expansion` | Drop [A,C,B] | A=(0,1,0), B=(1,0,0), C=(1,0,1), D=0 gives only this term, equal to 1. Translating B to the origin moves the value to the first term. |
| `rooted` | Replace B − A with A − B | A=(0,1,0), B=0, C=(2,0,0), D=(2,0,1) gives 2 and −2. |
| `projected` | Drop the axis square | The same frame has numerator 8 and T = 2. |
| `signed_rise` | Drop the length | The same frame has y = 4. |
| `sine_path` | Exchange A and D in T alone | Constant paths at that frame give positive sine and a reversed volume of −2. |

With ε = 2⁻⁵² and s = ±1 the CUT01 controls use A=(0,1+ε,s), B=0,
C=(1,0,0), D=(1,−1,s(ε/2−1)). All coordinates are binary64 values.
Their exact y = s(ε²−ε)/2 has opposite signs on the two sides, even
though both values are tiny. The exact coplanar control has x = −2.

These are real identities. Independent obligations include finite-word
decoding, signed integer products and carries, normalization and rounding,
the production degeneracy rule, the numerical angle and periodic fold,
and transfer to the penalty gradient. The sign proof supplies no lower
bound on the magnitude of a nonzero T. The AnTT project trusts its
configured native natural-number extension.
