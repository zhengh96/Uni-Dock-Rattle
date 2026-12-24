# UDR-FOLD01 · what survives rounding at the torsion cut?

Exploratory numerical follow-up to the disclosed synthetic CUT01
construction (plan eebe0ed, evaluator d03ba17). The collision and the
existing implementation are known. No blind data, engine changes, new
docking, performance or quality comparison. Work from 741d13b with unit
share and the piecewise kinds 0 and 1. Kind 2 has no fold.

Compare three arithmetic models in the neighborhood of ±π.

* Reconstruct the original binary64 periodic fold and strain ramp.
* Take the small difference from the stored π word directly. Preserve
  the zero convention at that word. Do not introduce an angular epsilon.
* Add the low word of mathematical π to the signed difference before
  computing its absolute value. This targets an angle interpreted as
  an exact binary64 input. It may lose a correct sign when that word
  instead came from rounded geometric arguments.

Use two **different** references. For a given stored angle, bound
mathematical π and evaluate the real profile on that exact input. For
CUT01 use the exact signed determinant of the represented coordinates
and bound the small angle by rational arctangent sums. Treat an exact
tip and a tolerance boundary separately, selecting zero there. Compare
signs, missing slopes and nonzero slopes on flat regions. Exercise both
signs of π, both adjacent words (the outer one is a periodic stress
case outside the principal range), offsets below and above the
stored tolerance, and the largest admitted tolerance. Report energy
and slope discrepancies separately.

Read the single completed CUT01 summary by external SHA-256. Verify the
ordered roster, image, exact witnesses, finite observed fields and
reconstructed arguments. Check the original model against the native
energy and weighted D.z component using CUT01's absolute 10⁻¹² alarm
and compare signs even inside the alarm. Preserve every disagreement.
The reconstructed atan2 output is unobserved. Reject an unconditional
fold-only fix for any new reversal, any wrong tip convention or any
lost nonzero slope. Do not infer implementation equivalence or molecular
incidence from this diagnostic.
