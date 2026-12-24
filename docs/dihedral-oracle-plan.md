# UDR-DIFF32 • gradients from the angle, independent of the returned Jacobian

Freeze before calculating component errors on the 32 exposed first-sweep
records. The eligible geometries, recorded words, frame and Jacobian
contracts and approximate analytic formulas have already been seen.
No new capture. Bind both the old roster and AXLIVE01 to their original
manifests. Include every occurrence in input order, including duplicates.
Stop with a retained failure if the payload, invocation, branch, stored
frame domain, gain domain or reference cannot be verified.

## Distinct reference

Use the projected rays p = A − B, r = D − C about v = C − B.
Let q = v · v, X = q(p · r) − (p · v)(r · v), Z = (p × r) · v.
The local signed angle is atan2(√q Z, X). Interpolate the three
polynomials of degrees at most 2, 4, 3 in each coordinate at exact
integer offsets. At zero, differentiate this angle before any evaluation
of a square root. Use an integer square root and outward rational
bounds with at least 160 fractional bits. This is an independent
calculation on stored coordinates. Do not use the gradient expressions
or centered floating-point differences as the reference.

Compare all 384 native components, ordered A, B, C, D. The six endpoint
absolute errors per occurrence must be at most 2⁻³⁶ rad/Å. Flag middle
component errors above 2⁻³⁰ rad/Å separately as a developmental alarm.
For both gains require absolute signed residual at most 2⁻³⁸ Å.
Use exact q in [1, 4] Å² and exact normal squares at least ¼ Å⁴.
Retain maxima by system. Count a failure if an enclosure straddles a
limit. Use asymmetric analytic and altered records including sign and
row permutations. At the negative real axis use the differential of
the locally unwrapped angle. Record that case explicitly. No claim for
the principal angle at a jump or the downstream potential. No
trajectory, timing, statistical or end-to-end proof conclusion.
