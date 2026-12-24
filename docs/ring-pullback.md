# RINGPULL01 · Active ring energy on moving vertices

## Design

Extend UDR-R1 R2 from [the area differential](ring-area.md) to one
active ring at `18476894`. Use its exposed synthetic five and six site
cycles. No dataset, docking run or independent holdout is involved.

Start from the real decreasing logistic of centroid distance times the
squared projection of oriented area divided by squared area length.
Derive both contributions on the same moving vertices, with fixed
target center, target normal, signed amplitude, slope and midpoint.
Require a genuine open interval around the evaluation point, strictly
positive centroid distance and area strictly above its positive gate.
The desired conclusion is the sum of the work on every site, using the
shared radial term and tangent crossed with the predecessor minus the
successor. Do not supply a radial derivative as a premise.

On the planar controls take amplitude −20, slope 3, midpoint 1 and
normal (3/5, 0, 4/5). Set the center one unit in x from its target.
Check a first-site displacement in x and z and a rigid translation.
Keep the signs, squared cosine, vertex count and closing edge observable.
For both sizes, also use a nonplanar control, perturb all coordinates
individually, and include positive and negative logistic arguments and
a nondefault negative slope. Evaluate the scalar directly by its quotient
and compare the host-form pullback to a symmetric difference using
90 decimal digits, step $10^{-24}$ and absolute tolerance $10^{-36}$.
Require rejection of incorrect signs, denominators and destinations
by direct AnTT failures with concrete witnesses. Keep zero radius, the
area switch and zero area outside the differentiability claim.

### Additional domain witness

After the general proof, require an inhabited open interval in AnTT.
For $0<u<2$ shear the five points $(p,q)$ from
$(0,0),(1/2,0),(1,0),(1/2,1/2),(0,1)$ to $(-pu,p,q)$.
Use the origin, target normal along x, a gate of $1/2$, signed amplitude
and slope one and midpoint zero. Require nonzero radial and angular
rates at $u=1$ in the independent scalar check. These points supplement
the first synthetic controls and do not relax their requirements.

## What is proved

[RingPullback.active](../analysis/src/RingPullback.antt) applies to one
ordered cycle. The constructors carry five or six indices. The same
cycle determines the centroid divisor $1/n$, the edges, and the order
and neighbours in the sum of work. For position paths $q_j(u)$ write
$v_j=q'_j(x)$, $C=\sum_j q_j/n$, $D=C-C_0$, $d=|D|$, and

$$
A=\sum_j(q_j-C)\times(q_{j+1}-C),\quad
L=|A|,\quad N=A/L,\quad c=N\cdot b.
$$

Here $C_0$ and $b$ are fixed. With signed amplitude $a$, slope $s$,
midpoint $m$ and $z=s(d-m)$, define $F=1/(1+e^z)$. The scalar
differentiated by the theorem is

$$
E=aF\frac{(A\cdot b)^2}{A\cdot A}.
$$

The `value` theorem gives $E=aFc^2$. Write

$$
G=-as\frac{e^z}{(1+e^z)^2}c^2\frac{D}{d},
\qquad T=\frac{2aFc}{L}(b-cN).
$$

The conclusion is the real path derivative

$$
E'(x)=\sum_j v_j\cdot
\left(\frac{G}{n}+T\times(q_{j-1}-q_{j+1})\right).
$$

In length units of Å, $A$ has units Å², $s$ has units Å⁻¹, $G$ has
units of energy per Å and $T$ has units of energy per Å². The scalar
path parameter can select any one Cartesian coordinate or simultaneous
motion. Reversing the cycle reverses both $T$ and the chord.

The proof uses the following facts.

1. `sigmoid` differentiates the reciprocal of the exponential denominator
   for any real $s,m$. The existing [alignment response](../analysis/src/Alignment.antt)
   increases with radius for its fixed slope and midpoint. The ring uses
   the decreasing response for positive slope. For the stable positive-z
   evaluation, `tail` proves $F=e^{-z}/(1+e^{-z})$ and invariance of
   the slope factor under negating $z$. For negative z the direct
   expressions already use $e^z$.
2. `centroid_velocity`, translation by a constant vector, `norm_slope`
   and `radial` supply the slope of $aF$. No scalar derivative or
   gradient of an energy component is an input.
3. [RingArea.area_velocity](../analysis/src/RingArea.antt) derives
   the velocity of the centered polygon, including the closing edge.
   [RingNormal.weighted](../analysis/src/RingNormal.antt) differentiates
   the product and its squared projection. `RingArea.assemble` distributes
   both parts over the same index occurrences.

### Applicability

The general helper `assembled` accepts any common domain. For the
scientific claim use `active`. It takes the velocity proof for every
index at $x$ and a witness that $x$ lies strictly inside
$(x-w,x+w)$. On that whole interval require $d^2>0$ and $L>g>0$.
The guard $g$ is an explicit real parameter. Using a smaller gate than
the host threshold can admit a skipped ring, for example $L=5\cdot
10^{-7}$ and $g=10^{-8}$. The real branch comparison needs at least
the host threshold, and a floating-point comparison also needs an
error margin. The host skips computed lengths below $10^{-6}$ and
evaluates equality. The theorem omits equality at the chosen gate.
It also omits the host's zero projection convention at $d=0$.

In [the host](../physics/src/objective.rs) the amplitude is
`-self.strength * k * w.k`. The caller supplies this value, slope,
midpoint, target center and the already normalized target direction.
The theorem works for any fixed $b$, including the intended unit vector.
It assumes no particular input validation or uniqueness of sites.
[The reader](../physics/src/input.rs) rejects repeated indices within
a ring. The theorem does not verify bias dispatch, the reader,
binary64 coefficients, floating-point errors, the equivalence of the
actual executed branch, array writes or accumulation between rings.
No new native execution or CPU share was measured.

## Witnesses and validation

For the first-site test the initial area length $L_0$ is 7 or 8.
Moving that point to $(u,0,u)$ gives $A=(u,u,L_0-u)$ and
$D=(1+u/n,0,u/n)$. For $|u|<1/2$, $L>6.5$ and $d>0.9$.
At zero the score is −6.4 and the rate is $9.6/n-9.6/L_0$.
The two nonzero terms catch a missing shared divisor, a single cosine,
a dropped tangent and a wrong first predecessor. Unit translations
at distance 2 with target normal along z and midpoint 2 give a rate
of 15, or 30 with the radius divisor removed. This last test was added
after the initial implementation.

For the extra shear, `witness` instantiates `active` on the specified
interval. The proof derives $A=(1,u,0)$ and
$d^2=1/4+4u^2/25$ there. At $u=1$, independent evaluation gives
a tilt term $-F/2$ and a radial term $-F(1-F)(4/25)/(2d)$.
Both are strictly negative. The witness proves the derivative at
that point. The sign check uses the separate decimal calculation.

Use the matching RingArea and RingNormal sources. In an isolated export
register `pub mod RingArea`, `pub mod RingNormal`, and
`pub mod RingPullback` in `analysis/src/Lib.antt`. The Python checks
alone do not invoke AnTT.

```sh
python3 -B -m pytest -q tests/test_ring_pullback.py tests/test_ring_area.py \
  tests/test_ring_normal.py tests/test_skill_discovery.py
cd analysis
"$ANTT" report --declared --no-cache -j 1 src
"$ANTT" print --standalone --no-cache src/RingPullback.antt active
```

### Scope of the recorded check

The isolated Linux check combined RingArea at `18476894`, RingNormal at
`64e6b624` and RingPullback at `e876affd`. AnTT admitted 278 declarations
in the analysis project, including all 40 in RingPullback. All 139
modules including dependencies were checked without cache. The trust
report lists the native `nat` extension and sets `clean` to false. It
reports no assumed declarations, and no module reports an axiom, hole
or admission by signature.

The original targeted Python run passed 43 tests across the four
original files, one of them the private skill-integrity tests.
The nonplanar controls compare 66 coordinate derivatives. Thirteen
separate mutations gave a direct `TypeMismatch` in the named declaration.
They cover the stable response, slope sign, radius divisor, five-site
share, six-site order, squared cosine in the value and radial load,
shared and tangent terms, closing chord, amplitude in both the general
and concrete derivatives, and replacing the shear velocity with zero.
An exploratory swap of the first two components of the shear area produced
`BoundaryMismatch`. This diagnostic is excluded from the semantic
control count. No whole-repository audit was run here.
