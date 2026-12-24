# BFGSSTEP01 · scalar continuation after nonzero curvature

Verified Rattle CPU time share is unmeasured. This UDR-R1 development
check at `55969cb6` uses five open synthetic scalar quadratics. The
[line-search](line-trial-native.md) and [ledger](line-ledger.md)
fixtures and the historical wrapper failure are known. The previous
continuation kept an unchanged gradient. This panel uses the retained
`8fdfb34f` diagnostic, SHA-256
`f8af70fe416f1ed3dfcc8c0b2f66c138a546c3a8942fb2b5e9cbbb9e7809e24a`.
It reuses no molecular inputs or withheld data.

Use f(x) = a(x − c)²/2 and g(x) = a(x − c) in dimensionless units.
The [driver](../bench/line_trial.rt) supplies replies in order.
Require every visit word, the final point, energy, norm, accepted count,
evaluation count and stop reason to match. Use zero tolerance and limit
two. Include all first-line rejections. Each expected reply must be
exactly representable and correspond to its prescribed coordinate.

| Case | a | c | Expected visits | Expected stop |
| --- | ---: | ---: | --- | --- |
| half | 1/2 | 0 | 4, 2, 0 | gradient |
| shifted | 1/4 | 2 | −2, −1, 2 | gradient |
| third | 3 | 0 | 1, −2, −1/2, 0 | gradient |
| fifth | 5 | 0 | 1, −4, −3/2, −1/4, 2⁻⁵³ | iterations |
| negative | −1/2 | 0 | 2, 3, 9/2 | iterations |

For positive curvature the exact scalar inverse secant is 1/a and
would take the second step to c. Test the independent hand fixtures
against rational arithmetic rounded to binary64 at each operation.
The fifth case predicts a residual after cancellation. The negative
case skips the update. These inputs do not probe a near-zero guard.

In isolated Rust development copies compare skipping both scaling and
update, omitting the first scaling alone, and omitting the matrix entry
alone. Keep the callback script fixed. Predict the first trial of the
second iteration separately for each control. The half and shifted
cases should expose the first
intervention and fail to distinguish the other two. Expect the fifth
case to distinguish all three from the intact path. Stop interpreting
the objective after any coordinate divergence. Report all agreements
and disagreements, including indistinguishable interventions.

Reject changed images, unexpected output bytes, missing or extra records,
timeouts, errors or a changed sequence. Retain raw requests, responses,
diagnostics and statuses for executed cases. Distinguish a mismatched
prediction from an invalid solver step. This checks observable behavior
of the scalar unbounded solver only. It cannot establish a general BFGS
invariant, hidden matrix writes, convergence, a multidimensional projected
step, docking accuracy or speed.
