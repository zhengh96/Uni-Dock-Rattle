# Cartesian Gaussian anchor

[`GaussianAnchor.real_anchor`](../analysis/src/GaussianAnchor.antt) covers one
fixed target, signed amplitude $A$, displacement $d$ in three dimensions, and
$\sigma>0$. Write $V=\sigma^2$. The independent potential and its derivative
with respect to the moving point are

$$
E(d)=A\exp(-d\cdot d/V),\qquad
\partial_j E(d)=-2d_j E(d)/V.
$$

There is no factor of two in the exponent. The origin, negative strengths
and zero strength are in the domain. The target, amplitude and width stay
fixed during differentiation.

## What the proof checks

* `along` differentiates the squared distance using
  [`Geometry.dot_slope`](../analysis/src/Geometry.antt), then applies the
  exponential chain rule and the product rule. `partials` constructs the
  three coordinate paths and their velocities. Its result contains three
  `DerivAt` judgments, including at the centre.
* `precision` proves $1/V=(1/\sigma)^2$. For $t=\exp(-\|d/\sigma\|^2/4)$,
  `exponent` and `value_order` give $A t^4=E$. With $p=A t$ and
  $q=t/\sigma$, the returned real factor $q$ is strictly positive.
* For each component $x=d_j$, set $u=x/\sigma$. The three booleans in
  `Choices` correspond to the small-amplitude path, the product order and
  the scale order of the [Rattle functions](../physics/src/lib.rt).
  The small-amplitude path computes $-2u q t^3 A$. The other path computes
  $b=(x p)/\sigma$ or $b=u p$, then $(-2 b) q t t$ or $(b t t)(-2q)$.
  `axis_order` covers all these choices. `real_anchor` allows different
  choices on all three axes and proves that the resulting components are
  the actual partial derivatives of the independent potential.
* `ordinary_order` covers the scalar slope in
  [`Bias::accumulate`](../physics/src/objective.rs). Dividing $E$ before
  doubling or dividing $-2E$ produces the same real Cartesian derivative
  after multiplication by the displacement component.

## Machine boundary

The [binary64 contracts](../physics/specs/Lib.antt) use rounded operations
and the exponential's `Near64` relation. The real proof has no premise
about rounded outputs and gives no floating-point error bound. In particular
the rounded square root need not square back to the input variance. The
proof does not certify branch guards, the zero shortcut, the foreign
function interface, accumulation across anchors, or instruction execution.

[The focused tests](../tests/test_gaussian_anchor_math.py) use independent
90-digit central differences and retain three binary64 counterexamples.
With $x=2^{-600},\ \sigma=2^{500},\ A=2^{1000},\ t=e^{-1}$,
normalizing $x$ first loses a nonzero component. With $x=2\sigma$,
$\sigma=2^{-250},\ A=2^{776},\ t=e^{-1}$, multiplying by $q$ early
overflows while delaying it gives a finite result. For $x=55$ and
$\sigma=1$ on a single axis, the quarter exponential rounds to zero.
These checks exercise the expressions individually.

## Reproduction

Use the pinned AnTT and its sibling toolchain layout. The analysis root
imports `GaussianAnchor`. Run from the repository root.

```sh
scripts/ci.sh proofs
python3 -m pytest -q tests/test_gaussian_anchor_math.py
(cd analysis && "$ANTT" report --no-cache src/GaussianAnchor.antt)
```

For negative checks, make one alteration per fresh copy of the proof and
require a direct rejection of the named declaration, with no dependency on
another failed declaration. The numerical test uses $d=(1,-2,3)$, $A=-7$
and $\sigma=2$ to distinguish the altered identities. These witnesses
apply to the unrestricted real order choices.

| Target | Independent alterations |
| --- | --- |
| `precision` | Replace the squared reciprocal by a single reciprocal |
| `exponent` | Replace one quarter by one half |
| `product_order` | Drop the reciprocal in the raw product |
| `scale_order` | Omit $q$ in the early order, or one $t$ in the delayed order |
| `axis_order` | Drop $A$ in the direct expression |
| `value_order` | Use three factors of $t$ |
| `along` | Reverse the derivative sign |
| `partials` | Use the third component for the second derivative axis |
| `ordinary_order` | Drop the reciprocal when dividing first |
