# Which hydrogen receives the Cartesian gradient?

Verified Rattle CPU time share is **unmeasured**. UDR-20261220-DIRECTION01
checks a selection convention in the [Cartesian objective](cartesian-objective.md).
The eight synthetic RD3 inputs use an existing [enumeration probe](cartesian-angle-gate.md).
This is an exposed diagnostic. It estimates neither docking quality nor the
frequency of ties.

## Decision rule

At the original coordinates, select the first largest direction weight.
[Topology](../physics/src/topology.rs) supplies ligand hydrogens by increasing
atom index and receptor hydrogens in input bond order.
[Role selection](../physics/src/score.rs) considers the ligand donor first.
When the receptor donor wins, only the ligand acceptor can move. The
ligand hydrogen must receive no contribution from this contact.

The [independent reference](../bench/direction_witness.py) uses the cosine
rule on the D–H–A triangle. With HD length a, HA length b and DA length
r in Å, the weight on these interior ramps is
\((a^2+b^2-r^2)/(2ab\,(-0.76604444))\). The mirror cases have exactly
equal squared lengths by construction. Distances and constants start
at their stored binary64 values. All sites are neutral and the only
heavy contacts are the designated pair and, where present, one extra
carbon contact. Both have strictly negative uncapped energy.

Differentiate the complete SEARCH energy for each maximizing branch
separately. Use 90 decimal digits and a symmetric step of 10⁻³² Å on
each ligand coordinate, holding the selected hydrogen and role fixed.
At a tie the maximum need not be differentiable. Differencing the maximum
itself could average the two competing derivatives. The checker compares
the energy and every ligand gradient component at absolute or relative
tolerance 5 × 10⁻¹⁴. This diagnostic tolerance provides no general
roundoff guarantee.

## Distinguishing inputs and observations

The two main sites are at (0,0,0) and (3.375,0,0) Å. Each explicit H
is displaced 0.75 Å towards the other site along x and ±0.75 Å along y.
Changing y to +1 Å reduces its reference weight from 0.633962 to 0.360157.
The two-H donors have a planar carbon antecedent 1.375 Å away along the
opposite x direction. This keeps the explicit H path active. The single-H
dual-role sites both use kind 7. The other pairs use kinds 5 and 10.

| Cases | Native selection inferred from gradients | Decisive gradient in score units/Å |
| --- | --- | --- |
| ligand-up, ligand-down | Ligand H1 despite H2 appearing first in the bond list | H1 y is +0.159243 or −0.159243 when its y coordinate changes sign. H2 stays zero. |
| ligand-second | H2 has strictly higher weight | H2 y is −0.159243. H1 stays zero. |
| receptor-up, receptor-down | Same coordinates, reverse the order of the two H bonds | Ligand acceptor y changes from −0.055047 to +0.055047. |
| role-tie, role-forward | Ligand donor wins the tie and the strict forward case | Ligand H y is +0.286638. Ligand N y is −0.187553. |
| role-reverse | Receptor donor has strictly higher weight | Ligand H stays zero. Ligand N y is −0.099085. |

All three role cases returned the same energy, −0.15762037710193944.
All five tied alternatives preserve the reference energy and fail the
gradient check. These negative controls substitute a competing branch
in the evaluator. They do not mutate the compiled engine. The probe
returned all 68 fields across eight requests. Compared with the rounded
reference outputs the maximum absolute differences were zero for energy
and 2.23 × 10⁻¹⁶ or less for gradient components. The result checks
observable outputs. It leaves the general host selection proof, cone
geometry, near ties that round differently and live array receipts open.

## Reproduction

Use evaluator `1570948efb40e3008745d5cbb7aff09c32ba85e9`, Python 3.12.2,
and the reviewed historical probe at SHA-256
`1072746a97f52f263354d5445447c8542b2f6ca5dc82436c45acf6deb0cb0a8e`.
The tests passed all 12 focused cases on Linux. The independent archive
check matched each request and every output word to the original streams.

```sh
set -eu
python3 -m pytest -q tests/test_direction_witness.py tests/test_angle_response.py
printf '%s  %s\n' 1072746a97f52f263354d5445447c8542b2f6ca5dc82436c45acf6deb0cb0a8e "$PROBE" | sha256sum -c -
python3 -c 'import json,sys; from bench.direction_witness import check; print(json.dumps(check(sys.argv[1]), indent=2, allow_nan=False))' "$PROBE" > direction-witness.json
sha256sum direction-witness.json
```

The JSON SHA-256 was
`97b86b4c055301f4d98fe3274d514f906103d4f3a186a80ef43e5826cb7b052a`.
The controlled record contains the executable, checker, inputs, both
output streams, return codes and test logs including the initial failing
tests. Its manifest SHA-256 is
`80c8cc9d364d1cc3b16e35a2c89352fd32cedaff8b818fe110e676c0430af6a1`.
Results on another build require a separate run and executable identity.
