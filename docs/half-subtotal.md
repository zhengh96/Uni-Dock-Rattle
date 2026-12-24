# Halving a rounded strain subtotal

Verified Rattle CPU time share is **unmeasured**. This is a conditional
arithmetic result for the [Cartesian strain term](cartesian-objective.md).
It covers the first return of [strain_finish](../physics/src/lib.rt)
when the input subtotal is correctly rounded and the weight is exactly
½. It leaves the geometry, the computation of the subtotal, the addition
to the prior energy and the derivative outside its scope.

## Error budget

Use energy units and put $m=2^{-1074}$, the least positive binary64
value. Write $R$ for nearest binary64 rounding with ties to even. Let
$x$ be the exact nonnegative subtotal, $s=R(x)$ and $y=R(s/2)$.
For $0\le x\le 2^{-1022}$, including zero and the first normal,
[HalfSubtotal.bound](../roundoff/src/HalfSubtotal.antt) proves, on
rational inputs, that the returned term is finite and fits binary64,

$$
 |y-x/2|\le 3m/4,\qquad |y-R(x/2)|\le m.
$$

Each rounding contributes at most $m/2$. The first error is halved
before the second rounding. The triangle inequality alone gives
$5m/4$ against direct rounding. Both returned values are integral
multiples of $m$, which excludes a difference strictly between $m$ and
$2m$. The theorem takes the [generated pair of postconditions](../roundoff/src/GradientNative.antt)
and recovers the weighted term from the first clause, with no bound
on the returned word as an assumption.

For a Dedekind real $x$, `bracket` accepts rational endpoints in that
range enclosing $x$ which both round to the stored word. It yields
`Rounds` for the subtotal and the same $3m/4$ bound against the exact
half. The rational and real statements use the stored binary64 word
4602678819172646912 for ½.

## A one-unit difference

The 45-case height comparison at d050156 motivated this check. The
example with $k=3$, $b=0$, $\tau=m$ and kind one reported the three
words below. The following calculation concerns the rounding order.
There is no machine proof here that the geometric example yields an
exact subtotal inside this interval.

For $8{,}010{,}530.5 < x/m < 8{,}010{,}531$, `window` proves that
the subtotal rounds to $8{,}010{,}531m$. Halving the stored word lands
exactly on a tie and rounds to $4{,}005{,}266m$. Direct rounding gives
$4{,}005{,}265m$. The two endpoints must be excluded. At the lower
one the subtotal rounds to the even predecessor, and at the upper one
the exact half already lands on the tie. The staged and direct answers
agree at both endpoints.

`real_window` transfers this result to any real bracket wholly inside
the open interval. `witness` and `mismatch` instantiate it with the
exact dyadic subtotal $32{,}042{,}123/2^{1076}$ and a zero prior.
The staged result exceeds the exact half by $5m/8$. Uniqueness of
rounding rules out the staged word as the single rounding. A routine
implementing two binary64 operations can exhibit this discrepancy
while satisfying its contract.

## Recheck

Use the toolchain pinned by `versions.env` in the sibling toolchain
checkout. Include `pub mod HalfSubtotal` among the module declarations
at the top of `roundoff/src/Lib.antt`. The focused check used this
registration in an isolated export.

```bash
python3 -B -m scripts.research skills
python3 -B -m pytest -p no:cacheprovider -q tests/test_half_subtotal.py tests/test_skill_discovery.py
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt report --no-cache --no-advice src/HalfSubtotal.antt)
```

The [independent tests](../tests/test_half_subtotal.py) compare integer
quotient and remainder arithmetic against host binary64 conversion and
multiplication. They cover both directions, both excluded endpoints,
zero and the first normal. The proof-surface test only checks that the
named obligations and words are present. The checker establishes the
declarations. No native probe was run for this arithmetic result.

The focused Linux run admitted 20 declarations, with all 210 imported
modules checked afresh, no assumptions and no holes. The native `nat`
extension is trusted and the report has `clean: false`. The original run, which also included the private skill-integrity tests,
passed all 23 Python checks. Six independent changes were each directly rejected
with `TypeMismatch` at the owner below. Restore the original after each.

| Owner | Change to the claim | Counterexample |
| --- | --- | --- |
| `witness` | Require the stored product to equal `single` | Dyadic sample |
| `window` | Expand `Cell x` in this signature only and include the lower endpoint | Subtotal 8,010,530 units |
| `window` | Expand `Cell x` in this signature only and include the upper endpoint | Direct half 4,005,266 units |
| `bound` | Replace the absolute error ceiling $3m/4$ with $m/2$ | Error $5m/8$ |
| `bound` | Demand strictly less than $m$ against single rounding | Difference $m$ |
| `real_window` | Demand `r.0 ≡ single` | Both bracket endpoints equal the dyadic sample |
