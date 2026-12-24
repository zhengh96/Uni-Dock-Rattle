# RINGNORMAL01 real derivative of the ring alignment

## Specification frozen before the proof

The baseline is `141340b8`. Fix a target vector b and vary the oriented
area A. Check the real quotient (A·b)²/(A·A) independently of the
implementation's normalized vectors. Given component derivatives d, the
target derivative is the dot product of d with

```
n = A / |A|
c = n · b
T = (2 c / |A|) (b − c n)
```

This is a squared cosine when b is a unit vector. Preserve its actual
magnitude in the formula. Require positive squared length and exclude
the area switch explicitly in the application to the active branch.
Offer a genuine open-interval entry point. Do not take a derivative of
the length, normalization, angle or score as a premise.

Use exact polynomial coefficients along A + t d as the independent test.
Include radial motion, both signs, a unit target, a scaled target, a
different length, zero area, equality at the switch and a transverse
example with nonzero slope. Change the sign, projection, length or
factor of two to check that errors are detectable. This stage concerns
only the real directional derivative. CPU time share is unmeasured.

## Result and use

[`RingNormal.along`](../analysis/src/RingNormal.antt#L127) accepts
`b a ok x h v velocity`. The vector b stays fixed, a is the oriented
area curve, `ok : Geometry.Regular a` supplies positive squared length
throughout its domain, and `velocity : Geometry.Velocity a x h v` supplies
the three component derivatives at x. Its conclusion is `DerivAt` for the
quotient with slope T·v. In the units of the [ring implementation](../physics/src/objective.rs#L33-L66),
A has units of squared length and T has units of inverse squared length
for dimensionless b. The conversion from a polygon's accumulated area
to a geometric area would rescale both A and v. Keep their conventions
identical when supplying the velocity.

Write D = A·b, s = A·A and j = 1/s. The proof differentiates the
reciprocal and products directly. With d = v·b it obtains

```
(d D + D d) j − D² j² (v·A + A·v).
```

`GaussianAnchor.precision` supplies j = i² for i = 1/√s from the
positive square root and its square identity. `projection` proves
the polynomial equality to T·v. `perpendicular` independently proves
T·A = 0. Neither result uses a derivative of √s. `square` identifies
the quotient with c².

For an amplitude path F, `weighted b a ok f x h v df velocity radial`
applies the product rule. The extra premise `radial` is a derivative
of F alone. The result is F′ c² + (F T)·v. Choosing F equal to the
signed amplitude times the distance response gives the scalar
multiplier in the host tangent. Deriving F′ from positions and
constructing the area velocity from ring vertices are separate tasks.

The general `DerivAt` theorem is relative to the supplied domain. A
singleton would not establish a physical two-sided slope. Use
`active gate x r h b a away v velocity` for a nonempty open interval
centered at x. Its evidence `h : Window x r x` entails positive radius.
`away : Above gate a` requires a positive gate and |A| strictly above
that gate throughout the interval, so it implies regularity. The
application deliberately excludes equality at the host's 1e−6 switch,
even though the host computes a value there. No claim is made about
crossing the switch, rounded branch agreement, the exponential,
component write errors or full objective correctness.

## Evidence and controls

`separated` and `witness` use A(t) = (1,t,0) on the whole real line,
b = (1,0,0), and the stricter illustrative gate ½. The score
1/(1+t²) has slope −½ at t = 1. The unit target and nonzero derivative
distinguish the sign and factor of two without boundary assumptions.

The independent [fraction tests](../tests/test_ring_normal.py) match
the linear coefficients of score times denominator against the numerator
for 540 area, target and velocity triples, also checking orientation
and scale. The first run caught an incorrect manual expectation on
A = (3,4,0), b = (1,0,0), v = (0,1,0). The derivative of
9/(9+(4+t)²) at zero is −72/625. Dropping the tangent projection
gives zero, and using j = 1/5 instead of 1/25 gives −72/25.
The corrected red run passed all three numerical checks and failed
only on the missing module.

Six statement changes failed directly in their named declarations.
Deleting the projection in `projection` caused `RewriteNoOccurrence`.
Replacing i² with i, halving the tangent in `along`, replacing c² by c
in `square`, omitting F′ in `weighted`, and reversing the sign in
`witness` each caused `TypeMismatch`. For A = e₁ and b = −e₁, c = −1
but the score is +1. Keeping those two vectors fixed and using F(t) = t
gives a full derivative of +1 even though T·v is zero.

With `pub mod RingNormal` in the analysis registry, use the pinned
checker from the project root.

```sh
python3 -B -m pytest -q tests/test_ring_normal.py tests/test_skill_discovery.py
(cd analysis && "$ANTT" check --no-cache -j 1 src/RingNormal.antt)
```

In the original run the two test files, one of them the private
skill-integrity tests, passed 23 checks. The fresh AnTT check accepted 23
RingNormal declarations with no holes. The focused no-cache audit used
the seven local modules in its dependency closure and checked 135
modules including imports. It retained the project’s trusted native
natural-number operations and used no assumed declarations. This
audit excludes the rest of the project and native code generation.
