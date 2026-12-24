# Composed Vina contact before electrostatics

The live call to [pair_contacts](../physics/src/lib.rt) returns three
tuples. Its diagnostic entry emits every field as a binary64 word.
The optimizer consumes the last energy and radial derivative and the
direction partial. The score breakdown uses the six individual terms.

| Slots in the diagnostic | Meaning |
| --- | --- |
| 0–10 | [Two Gaussians and overlap](pair-binding.md), including the rounded energy and radial derivative in 9 and 10 |
| 11–16 | [Hydrophobic and aromatic](hydrophobic.md) switch and components, with cumulative values in 15 and 16 |
| 17–22 | [Hydrogen bond](hbond.md) with direction partial in 19, component in 20 and final values in 21 and 22 |

The hydrophobic flag enables the second tuple. Aromatic contact needs
both that flag and the aromatic flag. Hydrogen bonding requires its
own eligibility flag and a strictly negative represented gap. A disabled
tuple contains four positive zeros and the two preceding accumulators.
The test covers all eight flag combinations, including the case in which
aromatic contact is requested without hydrophobic eligibility.

## Mathematical guarantee

Use canonical finite binary64 inputs with absolute surface gap at most
6 Å and all six coefficients and the direction multiplier of absolute
value at most 1. Add the applicable real terms in the references above.
With their one-sided conventions, the absolute error bounds are

| Quantity | Upper bound |
| --- | --- |
| Energy (kcal/mol) | 2⁻³⁹ + 2⁻⁴¹ + 2⁻⁴⁰ + 2⁻⁴¹ |
| Radial derivative (kcal/(mol Å)) | 2⁻³⁵ + 2⁻³⁹ + 2⁻⁴⁰ + 2⁻⁴¹ |
| Derivative with respect to direction (kcal/mol) | 2⁻⁴¹ |

[ContactBounds](../roundoff/src/ContactBounds.antt) derives the two
successive accumulator ranges. The [composition theorem](../roundoff/src/ContactJoin.antt)
uses only the external domain and 23 postconditions. It establishes
finiteness and agreement with the independent real reference within the
bounds above. The result starts at the represented gap and direction.
Selecting pairs, forming those inputs, converting partials to Cartesian
gradients, optional electrostatics, capping and wider sums lie outside
this theorem. The executable still requires a native verdict.

## Checks

Run `scripts/ci.sh proofs` and `scripts/ci.sh development` independently.
The [source checks](../tests/test_contact_join.py) compare each contract
slot with the mathematical premises. The [numerical checks](../bench/check_contact_join.py)
use the actual preceding tuple, an independent 100-digit reference and
fixed boundary neighbors. Development build 78c2c3a passed 1,224 rows,
rejected 37 invalid inputs and matched the preceding development build's
response bytes for 1G9V, 1S19 and 2BSM. These comparisons measure
regression on fixed inputs. They cannot establish quality or performance
on a new workload. The native gate `scripts/ci.sh rattle` additionally
requires the compiler to reject changed guards and accumulator routing.
