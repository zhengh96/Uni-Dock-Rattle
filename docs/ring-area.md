# RINGAREA01 · Pulling back an oriented polygon area

## Question and fixed controls

At `141340b8`, [Alignment](../analysis/src/Alignment.antt) treats radial
response and the effect of errors in distance. This extension to UDR-R1 R2 concerns
the unnormalized area in [Ring::add_gradient](../physics/src/objective.rs).
For a fixed covector T, differentiate T dotted with the sum of centered
edge cross products. Require a velocity pairing with T crossed into
the previous position minus the next position at every vertex. Allow
the common center to vary, including the arithmetic mean of moving
points. Keep the closing edge and count each vertex occurrence.

Use the ring sizes accepted by [the reader](../physics/src/input.rs),
five and six. Check synthetic planar and nonplanar points with exact
rational arithmetic, each basis motion, simultaneous motion, translation
and reversal. For affine motion with the true centroid the projected area
is at most quadratic, so the symmetric difference is exact. Require
counterexamples to a missing closing edge, swapped chord, and subtracting
the centroid velocity only from the moving site. Require direct rejection
of false statements by AnTT without its cache. No molecular data,
empirical error tolerances, native coverage or benchmark endpoints enter
these controls.

### Extension for the shared term

After the area-only check, extend the scalar observable by the pairing
of the same moving centroid with a second fixed covector G. Check the
sum of the two contributions at each vertex. With a unit x displacement
at the first vertex and G = (7, 0, 0), require the extra rate 7/n.
With a common unit x translation require the rate 7. Omitting the
division by n, dropping the closing predecessor, or giving only the first
site the shared term must change a control. This addition uses only the
same synthetic points.

## The real model

For an ordered list with first index `a` and tail `xs`, let $q_j$ and
$v_j$ be position and velocity along a path. Write $r=1/m$ for $m$
vertices. Let $C=r\sum_j q_j$ and take cyclic subscripts. The area
vector used here is twice the usual oriented polygon area,

$$
A(O)=\sum_j(q_j-O)\times(q_{j+1}-O).
$$

For positions in Å, $C$ has units Å and $A$ has units Å². The fixed
covectors $G,T$ can have units of energy per Å and per Å² respectively.
[RingArea](../analysis/src/RingArea.antt) proves

$$
\frac{d}{ds}\left[G\cdot C+T\cdot A(C)\right]
=\sum_j v_j\cdot\left[rG+T\times(q_{j-1}-q_{j+1})\right].
$$

The equality holds for any fixed real $r$. Use $1/5$ or $1/6$ for the
corresponding ring. The hypotheses are the three scalar path derivatives
per index in [Geometry.Velocity](../analysis/src/Geometry.antt) on a
common domain, at one parameter value and witness. No derivative of a
ring response is assumed. Full real paths and arbitrary affine motions
are admissible. The cyclic proof works for any nonempty finite index
list. Repeated indices contribute once per occurrence with the same
motion. The reader rejects repeats within a ring.

* `shift` and `centered` telescope the two origin terms of every
  projected edge. For an open path they leave an endpoint difference.
  A closed path cancels it pointwise, even for a moving common origin
  $O(s)$ with no differentiability assumption.
* `edge_slope` differentiates both endpoints. `walk` collects incoming
  and outgoing terms by induction. `pullback` uses the last vertex as
  the first predecessor and the first vertex as the closing successor.
* `centroid_velocity` yields $r\sum_j v_j$. `area_velocity` recovers
  all three coordinates of $\sum_j(q_{j-1}-q_{j+1})\times v_j$ via
  basis projections. `dot_work` contracts this vector with any $T$.
* `combined` proves the displayed derivative directly. `assemble` gives
  the algebraic equality from $G\cdot C'+T\cdot A'$ to the same
  per-site expression for callers supplying outer partial derivatives.

## Limits at the implementation boundary

[The host](../physics/src/objective.rs) uses the previous minus the
next position at the index being updated. In real arithmetic, on a
smooth active branch with $L=|A|$, $n=A/L$, $c=n\cdot n_0$,
$d=|C-C_0|>0$, and energy $a f(d)c^2$, the intended outer partials are

$$
G=a f'(d)c^2(C-C_0)/d,\qquad
T=(2a f(d)c/L)(n_0-cn).
$$

These quantities would be evaluated at the point of differentiation
and held fixed for this pullback. RINGAREA01 does not establish the
normalization, radial law, their implementation or the chain rule for
the full energy. At zero centroid distance the source selects zero
radial projection. It skips the ring for computed area length below
$10^{-6}$. No differentiability claim covers either branch boundary.
Reversing the cycle negates the area derivative at fixed $T$. For the
squared alignment law, $T$ itself changes sign as well.
The proof concerns exact reals. It supplies no binary64 error bound,
branch guarantee, index-to-array refinement or accumulated writeback.
Verified CPU time share is unmeasured.

## Falsification and replay

Take the planar fixtures in [the tests](../tests/test_ring_area.py),
$T=(0,0,1)$ and unit x velocity at the first site only. The area
velocity is $(0,0,-1)$ and the projected rate is $-1$. Reversing the
chord gives $+1$. Using the first point as its own predecessor gives
zero. Removing the closing edge changes the projected area at the
initial point by $-4/5$ or $-1$ and the derivative to $-6/5$ or $-4/3$,
for five or six sites respectively. The centroid velocity is
$(1/m,0,0)$, so $G=(7,0,0)$ gives a combined rate of $7/m-1$.
An unscaled shared term gives $6$ and subtracting the area work gives
$7/m+1$. Translating the whole ring at unit x velocity yields $7$.

`analysis/src/Lib.antt` registers `RingArea` for the project audit. The Python checks alone
exercise exact synthetic controls and check that named targets exist.

```sh
python3 -B -m pytest -q tests/test_ring_area.py tests/test_skill_discovery.py
cd analysis
"$ANTT" report --declared --no-cache -j 1 src
"$ANTT" print --standalone --no-cache src/RingArea.antt combined
```

In the isolated Linux export of the analysis sources at `943b5fb2`
with that temporary registration, AnTT admitted 215 project declarations
including 38 in RingArea. All 137 modules including dependencies were
elaborated and kernel checked in the run. There were no holes, added
axioms or assumed modules. Trust includes the native `nat` extension
(`clean: false`). The independent standalone print was inspected for the
type of `combined`. The print alone supplies no additional proof check.

Nine separate no-cache variants gave a direct `TypeMismatch` at the
intended declaration. They reversed the chord, omitted the closing edge
in `centered` or `combined`, used the first site as its own predecessor
in `pullback`, `area_velocity` or `dot_work`, removed the centroid factor
in `centroid_velocity` or `combined`, and negated the area contribution
in `assemble`. The nine Python cases and 18 policy tests passed.
This targeted result excludes the joint proof audit and native build.
