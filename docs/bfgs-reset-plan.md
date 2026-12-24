# BFGSRESET01 · reaching a rounded zero without projection

Verified Rattle CPU time share is unmeasured. This UDR-R1 open synthetic
development study follows the known BF01 projected counterexample and
[BFGSSTEP01](bfgs-step.md). Freeze the predictions before native execution.
Use the same [line probe](line-trial-native.md) image with SHA-256
`f8af70fe416f1ed3dfcc8c0b2f66c138a546c3a8942fb2b5e9cbbb9e7809e24a`.
No docking or withheld inputs are involved.

## Fixed scripts

Use zero tolerance and no bound or projection. Let b = 2⁻⁸⁰, z = b/2,
s = 2⁻⁴⁵, D = 2¹⁸⁰. The main scripts have limit four. Supply the
following ordered evaluator replies, with the same reply at both visits
to b. The repeated point must be rejected and the half step accepted.

| x | Energy | Gradient |
| --- | ---: | ---: |
| b | 4D | b |
| 0 | 3D | −1 |
| b | 4D | b |
| z | 2D | −2³⁵ |
| z + s | D | G |
| final trial | 0 | 0 |

The first update should give H = b. The second has negative curvature
and should leave H unchanged. At the third, predict the following results.

| Case | G | Stored y | Predicted entry | Final trial |
| --- | ---: | ---: | ---: | ---: |
| factor | 2⁹⁰ | 2⁹⁰ | 0 | −2⁹⁰ |
| entry | 2⁸⁷ − 2³⁵ | 2⁸⁷ | 0 | −G |
| positive | 2⁸⁶ − 2³⁵ | 2⁸⁶ | 2⁻¹³¹ | z + 2⁻⁹⁶ |

The first case loses the unit addend in the factor. The second keeps it
but loses the residual in the entry. The third should retain the positive
secant. Compare the first two with both the exact scalar secant on the
same stored inputs and retention of H = b. Also test a limit-three script
starting at −1, with gradients −1, −2⁻⁵⁵, 2, 0 and energies 3, 2, 1, 0.
Predict visits −1, 0, 2⁻⁵⁵, −2. Here H before the loss is already one,
so retaining it cannot be distinguished from resetting to identity.

## Rejection criteria

Check every binary64 visit, all accepted and rejected Armijo decisions,
curvature guards, and the final reply with zero energy, zero norm,
gradient stop and exact step and evaluation counts. Test the coordinate
predictions with separate hand controls. In disposable development copies
try retaining the old H instead of writing zero and omitting the
nonpositive descent reset. The former should change only the two
nonidentity zero cases. The latter should leave an unused reply in all
three zero cases, forcing driver status 2. Stop interpreting replies
after the first visit divergence.

Reject a changed image, missing or extra evidence, unexpected exit,
timeout, diagnostics, altered requests or mismatched replies. Keep failed
observations. A matching visit is only evidence of observable behavior.
Neither the hidden matrix nor a particular reset implementation is
directly observed. These fixed scripts give no molecular incidence,
objective smoothness, convergence, speed or general proof.
