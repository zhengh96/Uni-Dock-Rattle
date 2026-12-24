# UDR-CUTENERGY01 · recovering a small positive rise

## Frozen exploratory design

At 9af70e2 the positive-tolerance branch comparison near the negative
axis uses exact polynomials. The energy path still subtracts the
represented tolerance from an approximate angle. TOL01 at 08d0dce
already exposed its synthetic controls, exact-angle reference and
nine losses of positive half-weighted energy. This follow-up uses
that full development roster and no molecular input or new docking.

Use all 31 unmodified TOL01 rows. Pin the expected JSON SHA-256 to
`86484a20851dc16a5389a9583f4f7d864a63a2952fed8ec8f72cd48e4bf486e9`
and verify every request. Separate exact skipped frames, the original
ideal guard slice and other retained rows. Reconstruct geometry from
the four stored points, without the reference angle or observed fields.
Use piecewise kinds 0 and 1 and positive tolerance below the corresponding
stored half period. Restrict the exact angle by tan² δ ≤ 2⁻³⁸, with the
same half-weighted energy target as TOL01. Record every domain exit.

Convert the cosine residual to sin(δ − τ) by dividing by sin(δ + τ)
on the active side. Bound the denominator with integer square roots
and the inverse sine with a rational series. Limit the cosine expansion
to eight nonconstant terms. Require a positive interval whose width is
at most 2⁻⁸⁰ times its lower endpoint on every retained active case.
Require a unique binary64 rounding for both the rise and the standalone
half-weighted energy. Distinguish real positivity, underflow and flat
outputs. Reject an unresolved interval as evidence of agreement.

Check the branch, frame, rise bounds against the independent arctangent
enclosure and energy words against all frozen references. Isolate the
nine known losses. Also send just the rounded rise through the existing
ramp's operation order. Keep word disagreements in this second experiment
and test amplification of a rise rounded to zero. Include a control
for an insufficient series budget. No real-valued derivative, formal
machine proof, host call coverage or performance claim is at stake.

## Decision

On the 31 exposed rows, the residual method recovers the nine lost
positive energies. Keep the rise as a scaled quantity or an interval
through the energy multiplication if the result must round correctly.
Passing only a binary64 rise to the present ramp leaves six energy
differences of one or two units in the last place (ulps). It also
admits a complete loss under amplification. This prototype changes no
production path.

## Exact quantity and bounds

Inputs to [estimate](../bench/cut_energy.py) are four finite binary64
triples A, B, C, D, a positive stored tolerance τ in radians, kind 0
or 1 and a nonnegative finite stored share s. Require τ strictly below
the current binary64 value of π/(kind + 2). Exact rational arithmetic
on the represented coordinates computes

    u = B − A, v = C − B, w = D − C
    a = u × v, b = v × w, q = v·v
    X = a·b, T = a·w, V = X², W = q T².

The vector identity a × (v × w) = v (a·w) gives the squared ordinate
of the engine's atan2(Y, X) as Y² = W. For X < 0
the distance to the principal cut is δ = atan(√(W/V)). Either sign
of Y therefore has the same energy. Use nondegenerate geometry and
W/V ≤ 2⁻³⁸ so that δ ≤ 2⁻¹⁹ radians. Both piecewise folds are on
their local branch here. We seek h = max(0, δ − τ) and the real
half-weighted contribution s h / (2 (H − τ)), with H = π/(kind + 2).
For a geometric skip we still report the underlying rise but set the
energy target to zero, as specified by TOL01.

The guard in `9af70e2:physics/src/angle.rs` uses the sign of

    2W + (cos(2τ) − 1)(V + W) = 2(V + W)(P − Cτ)
    P = W/(V + W) = sin²δ,  Cτ = (1 − cos(2τ))/2 = sin²τ.

Since both angles lie in [0, π/2], h is positive exactly when P > Cτ.
For k = 1 through 8, add alternating terms ±(2τ)²ᵏ/(2 (2k)!) to
the partial sum for Cτ. Their magnitudes decrease from k = 1 because
the next-to-current ratio is at most π²/12. Odd sums bound Cτ above
and even sums below. Intersect with [0, 1] to obtain [L, U]. The
implementation returns flat when P ≤ L and pursues a positive rise
only when P > U. In particular it requires a strictly positive lower
bound even when an equality in the guard suffices to settle the sign.

For this positive branch use the product identity

    sin h = (P − Cτ) / sin(δ + τ)
          = (P − Cτ) / (√(P(1 − Cτ)) + √((1 − P)Cτ)).

Both denominator terms are nonnegative. The numerator subtraction
occurs in exact rational arithmetic. For a positive radicand r take
the grid step d = 2^(floor((bits(num r) − bits(den r))/2) − 120).
The integer square root of floor(r/d²) times d gives a lower bound.
One more grid step bounds the root above, unless already exact.
Use zero exactly for r = 0. The lower sum uses lower roots at U for
the first term and L for the second. The upper sum reverses these
arguments and uses upper roots. Dividing P − U by the upper sum and
P − L by the lower sum yields outward bounds for sin h.

For 0 ≤ z ≤ 1/2 the first three terms of arcsin z are
z + z³/6 + 3z⁵/40. The remaining coefficients are positive and at
most one because the coefficient of z^(2j+1) equals
binom(2j,j)/(4ʲ (2j+1)). The tail is bounded by z⁷/(1 − z²).
Apply the lower polynomial to the lower endpoint and the polynomial
plus tail to the upper endpoint. Monotonicity and h < π/2 give an
interval [l, u] containing h. The local inverse guard is an invariant
check. Indeed the first denominator root alone is at least
√(P(1 − U)) before grid rounding. For a positive argument the grid
step is less than twice 2⁻¹²⁰ times the root. Since U < P ≤ 2⁻³⁸,
the upper sine endpoint is below 2⁻¹⁸.

Require l > 0 and (u − l) 2⁸⁰ ≤ l. Consequently even choosing either
endpoint incurs relative error at most 2⁻⁸⁰ in real arithmetic.
Use the existing [Machin bounds](../bench/fold_check.py) for H,
divide the lower energy numerator by twice the upper width and
the upper numerator by twice the lower width. Require both endpoints
of each of the rise and energy intervals to round to one finite word.
This last implication uses monotonicity of round-to-nearest with ties
to even and trusts Python rational-to-binary64 conversion. For a real
value in the normal range the relative rounding error is at most 2⁻⁵³. In the
subnormal range use the absolute half-step 2⁻¹⁰⁷⁵. Real positivity
survives the analysis even when its binary64 word is zero.

## Outcomes and counterexample

The ideal slice additionally requires 1 ≤ q ≤ 4, −4096 ≤ X ≤ −1/8,
|T| < 2, W/V ≤ 2⁻⁴⁰ and s ≤ 2²⁴. The exact skip check takes precedence
when min(q, a·a, b·b) is strictly below the stored value of 1e−16.
These exact tests do not observe the rounded host frame or dispatch.

| Slice | Active | Flat | Unresolved | Single-round energy matches |
|---|---:|---:|---:|---:|
| Ideal | 16 | 11 | 0 | 27 |
| Other retained | 2 | 1 | 0 | 3 |
| Skipped | 1 | 0 | 0 | 1 |

The two independently computed intervals overlapped for each rise
and rounded to the same word. The maximum observed positive interval
width divided by its lower endpoint was about 4.704 × 10⁻³⁴. At most
four nonconstant cosine terms were needed. The original nine lost
values were positive in both energy treatments. Four of the oblique
middle cases and two oblique below cases still exceeded the correctly
rounded answer when using the staged ramp. That path rounds h first,
then computes s × h, divides by the stored half period minus τ and
applies the factor 1/2, with binary64 rounding after each operation.
The comparison models this arithmetic in Python without a native run.

For an independent stress case let m = 2⁻¹⁰⁷⁴, τ = m, A = (0,1,0),
B = 0, C = (1,0,0) and D = (1,−3/4,m). This lies in the ideal slice.
With t = 4m/3, the bounds t − t³/3 < atan t < t put h strictly
between zero and m/3. Thus the rise rounds to zero. For kind 0 and
s = 2²⁴ the half-weighted energy 2²⁴ h/(π − 2m) rounds to 1,780,118
times m. The staged ramp returns zero. With s = 1 the correctly
rounded energy is itself zero. The two outcomes distinguish a lost
representable contribution from unavoidable final underflow.

## Reproduction and limits

The [synthetic generator](../bench/tolerance_oracle.py) is included
with this study. Use fresh paths and the same absolute `FIXTURES`
in both commands. The historical release did not include this module.

```sh
python3 -B -m bench.tolerance_oracle "$FIXTURES"
# From the CUTENERGY01 checkout
python3 -B -m pytest -q tests/test_cut_energy.py
python3 -B -m bench.cut_energy "$FIXTURES" "$REPORT"
```

The Python 3.12.2 run passed ten tests. The first isolated generator
export lacked the alignment helper. Restoring its original imports
produced the pinned fixture. Report SHA-256 was
`0fd32de605db8e33e29ac883bb768a4c3f788fe8d9858aaf7ac4c6bd5e61a2b6`.
The report tests the single-round estimator and records all staged
differences separately. The Python API exposes exact rational endpoints
as `rise` and `target`. Invalid inputs raise ValueError. Outside geometry
returns `outside`. An inconclusive sign, insufficient relative precision
or ambiguous rounding at the work cap returns `unresolved` without a
numeric substitution. The method does not cover zero tolerance, kind 2,
all near-cut host decisions or a bounded-cost native implementation.

The design and tests were committed as c5033d8 and 800a67c before
notice of the related Rattle-Evolve RE-033 result. The initial formula
and local diagnostic were developed without consulting that work.
No priority or novelty claim follows.
