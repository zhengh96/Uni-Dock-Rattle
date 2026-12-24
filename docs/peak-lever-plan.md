# PEAK03 • a finite quotient can still overflow in a Cartesian write

This exposed synthetic counterexample follows independent code review.
Before running it, keep PEAK02 intact. Add two signed RD3 requests at
z = ±2⁻¹²⁰, the same tolerance and share 2⁹⁶⁸ as its boundary. Change
only A.y from 1 to 1/32 Å. The signed angle remains atan(z) and the
normal square 2⁻¹⁰ exceeds the degeneracy threshold. The represented
quotient has magnitude 2¹⁰²⁰. After multiplication by 1/2, a Jacobian
component of magnitude 32 takes the product to 2¹⁰²⁴.

Predict the b7f65fc control keeps zero gradient and score 2⁹⁶⁷ while
b33ff95 reaches the explicit nonfinite gradient diagnostic on both
inputs. Exclude parser and other errors as evidence. Test a revision
against the identical bytes only after preserving both outcomes.
Require all components finite and unchanged from the control when
a proposed correction would overflow. Also exercise a late failure
from the last site, an addition into a near-maximum incoming field,
and a safe neighbor. No partial update is acceptable. Preserve the
six small signed components in the original CIS01 recovery examples,
and all PEAK02 behavior. The intended fallback keeps the historical
convention outside the supported correction domain. It cannot supply
an accurate rate in that domain or guarantee finiteness of later steps.
