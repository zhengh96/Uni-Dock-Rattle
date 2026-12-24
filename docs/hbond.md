# Hydrogen-bond energy and partial derivatives

Let L = −3152519739159347 / 4503599627370496 Å and d denote the
represented surface separation in Å. The potential is w V c for weight
w and a supplied direction factor c. V = clamp(d/L, 0, 1). Its radial
slope G is 1/L for L < d < 0 and zero elsewhere, with the constant
side selected at each endpoint. The returned fields target

    V, G, w V, w V c, e + w V c, s + w G c.

The third field is the partial with respect to c. It can be nonzero even
when c = 0. The implementation multiplies before adding and keeps the
radial products in left-to-right order. Scoring requires an eligible
donor/acceptor pair and d < 0. Skipping this term preserves the incoming
energy and slope.

For finite canonical binary64 inputs with |d| ≤ 6, |w|, |c| ≤ 1,
|e| ≤ 128 and |s| ≤ 512, [hbond_return](../roundoff/src/Hbond.antt)
derives finiteness and agreement from the six clauses of
[add_hbond](../physics/src/lib.rt). The first two absolute errors
are at most 2⁻⁴². The other four are at most 2⁻⁴¹. The theorem starts
at the represented d, c, e and s. It excludes upstream geometry,
pair selection and accumulated input error.

The endpoint is significant. The stored L exceeds −7/10 by exactly
1/22517998136852480 Å. At d = L, the stored switch has slope zero
while the exact decimal version has slope −10/7. The theorem
`decimal_knot` checks this discrepancy. The radial increment identity
only compares points on the same branch.

Run `scripts/ci.sh proofs` for the AnTT checks and
`scripts/ci.sh development` for the rational reference, bit ordering
and input bounds. Development build b342256 passed 2,300 valid and 22
invalid requests. The maximum absolute energy and radial errors were
1.09e−14 and 4.49e−14 after rounding up. The fixed Astex requests 1G9V,
1S19 and 2BSM returned the same bytes as the preceding development control.
These samples do not establish noninferiority. Native execution and
rejection of the four implementation mutants require `scripts/ci.sh rattle`.
