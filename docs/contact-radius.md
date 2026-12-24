# Radius at a strict contact

A contact is inside when the exact squared distance q between stored
coordinates is strictly below 64 Å². Let s be the result of three
binary64 subtractions, three separately rounded squares and two
left-associated rounded additions. Let r be the correctly rounded
square root of s. Write U = 2⁻⁴⁶ Å² for the spacing just above 64.

[ContactRadiusBounds.interior_bounds](../roundoff/src/ContactRadiusBounds.antt)
proves that six canonical finite binary64 coordinates and q < 64 imply
a valid s in [0, 64 + U] and a valid r in [0, 8]. It needs no absolute
coordinate bound. The separate decision procedure and its input checks
remain necessary. In particular r = 8 cannot decide membership.

## Sharp cases

Take a = `0x1.6a09e667f3bcdp+2`, t = 7 × 2⁻⁵⁴ and points (a,a,0)
and (t,t,0). Then q < 64 but s = 64 + U. The midpoint above 8 squares
to 64 + U + 2⁻¹⁰⁰, so r = 8. Raising s by one more spacing would
change r. [ContactRadius.contact_edge](../roundoff/src/ContactRadius.antt)
also certifies an exterior example with that larger s.

A bound on the sum of the three rounded squares alone is insufficient.
For the artificial operands 64, 9 × 2⁻⁵⁰ and 9 × 2⁻⁵⁰ the exact total
is below 64 + 5U/4. Each addition rounds up, giving 64 + 2U. The
`carry_example` theorem keeps this counterexample. The proof controls
the last operand independently when the first sum rounds above 64.
When both initial squares are at least 16 their spacing further
restricts possible carries.

## Checks

Use `scripts/ci.sh proofs` for the uncached standalone proof audit and
14 targeted negative tests. Run `scripts/ci.sh development`, then
`python -m bench.contact_domain build/dev_numeric` for the separate
rational checks of 27 scale combinations, all 441 ordered site-radius
pairs and the directed floating-point examples. The development probe
checks 3,078 inputs with 2,196 distinct coordinate tuples. Of 2,162
interior tuples, 110 have s > 64. Fifteen exterior tuples give 64 + 2U.

The probe restricts coordinates to magnitude 16,384 Å. Both analyses
assume the specified operation order, round to nearest with ties to even
and gradual underflow. This is a pointwise result. It does not establish
neighbor enumeration, compiler conformance, score accuracy or search
quality. Native verified Rattle CPU time share is unmeasured.
