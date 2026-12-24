# UDR-CUT01 • principal angle versus the selected torsion slope

Exposed, synthetic developer test. The exact-sign collision was proposed
during review of the differential. The downstream predictions below have
not been checked in the native program at the time of this plan.

Use four carbons A = (0, 1+d, s), B = 0, C = (1,0,0),
D = (1,−1,s(−1+t)), with d = 2⁻⁵², s = ±1 and t in
{0, d/2, 2d, 2⁻²⁰}. Add two exact-cut controls with d = t = 0.
Use the [isolated SEARCH construction](../bench/strain_panel.py),
no pair contributions, unit share and zero tolerance. Run the three
potential kinds for each geometry. Keep the inputs and all outputs,
including failures, without replacing any result.

For x < 0 and nonzero y, derive the sign of the exact angular offset
from the determinant of the two transverse rays, using rational arithmetic
on stored coordinates. For kind 1 the selected real rate has sign −sign(y)
and magnitude 3/π in this neighborhood. The D z Jacobian component is
−1/(1+D_z²). Test the sign and absolute difference of the weighted D z
gradient. At y = 0 mark the nonsmooth tip separately and compare to
the selected zero convention only. Check the two other kinds separately.
Preserve the signed zero of the reconstructed floating arguments and any
energy and field deviations. Tolerance for a regression flag is 10⁻¹²
in score units and score units per Å. No relative error test near zero.

Primary challenge to the unguarded transfer is a non-cut pair with
opposite exact y signs but the same rounded argument words. A change of
principal value alone need not imply a change in a periodic potential.
A sign reversal between a smooth reference derivative and the native
field, or a nonzero component when the exact cut convention selects
zero, blocks unconditional transfer. No change to the endpoint rule,
no claim about incidence in molecules and no timing credit.

Use the [JACOBIAN01](dihedral-jacobian.md) native enumeration probe
c4538b9cff0084bcdde5fb847ca65675fd1318a7e310478f8d570298b51aa0f0
from d01471a with the archived matching verdict. Cross-check the
signed-argument construction against a mathematical witness separately.
The probe checks indexed and direct execution and exposes the final
field. Its output cannot authenticate unobserved intermediate words.
