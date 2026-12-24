# From a native dihedral frame to the exact branch

[Frame geometry](dihedral-frame.md) uses three different tests. The
first square measures the central axis in Å². Each other square measures
an oriented cross product in Å⁴. Compare each to the stored value
T = 2028240960365167 × 2⁻¹⁰⁴ in its own units.

Given the same four indexed positions, let q be one exact squared
quantity on the stored positions and s its native output. The following
bounds apply to binary64 under the existing rounding semantics, including
subnormal results. Require good finite input words, B and C components
bounded in magnitude by 16384 Å, and exact components of the three
bonds bounded in magnitude by 4 Å. No minimum length or angle is needed.

| Returned square | Relative e | Absolute d | Bound |
| --- | --- | --- | --- |
| Axis | 2⁻⁴⁹ | 2⁻⁹⁵ Å² | abs(s − q) ≤ e q + d |
| Each normal | 2⁻¹⁵ | 2⁻⁶⁹ Å⁴ | abs(s − q) ≤ e q + d |

[DihedralTransfer.measured](../roundoff/src/DihedralTransfer.antt)
establishes the three indexed envelopes and finiteness directly from
the frame postcondition. The [axis argument](../roundoff/src/DihedralMargin.antt)
uses the three ordered differences. Each [signed minor](../roundoff/src/DihedralMinor.antt)
has absolute error ≤ 2⁻⁴⁴ Å² after the two products and subtraction.
For a component x with perturbation δ, expanding the nonnegative squares
(x ± 65536δ)² controls 2xδ without dividing by x. The
[squared normal](../roundoff/src/DihedralNorm.antt) includes three
separately rounded products and both additions.

The `transfer` theorem uses all 19 native clauses. For a skipped frame,
one s < T − eT − d certifies an exact short member. For a retained frame,
all three s ≥ T + eT + d certify exact retention. Otherwise the
diagnostic leaves the exact decision unresolved. The represented
decision still follows from the contract. This result neither resolves
the full penalty roster nor bounds the angle, period reduction or
derivative. Input identity, instruction mapping and successful execution
remain separate obligations.

## Counterexamples

* Two adjacent y words near 6 × 10⁻⁹, with z = binary64(8 × 10⁻⁹),
  have exact squared sums on opposite sides of T. Both round to T.
  `threshold_collision` checks the strict inequalities and both ties.
* With factors 1 ± 2⁻²⁷ the exact minor is −2⁻⁵⁴, the stored value zero.
  `cancellation` rules out an unconditional small relative error.
* Interchanging the normals preserves the Boolean test. The first
  proof also rejected that change, so a direct diagnostic alone would
  overstate what the Boolean theorem established. `asymmetric` verifies
  a concrete native postcondition for squares (1,0,1).
  `flipped_impossible` proves the exchanged per-member claim false.

## Recheck

The [retrospective plan](dihedral-margin-plan.md) uses existing FRAME03
records. The three first calls at 00e0758 all met the domain and
certified active. No cases were dropped. The independent rational
checks on twelve synthetic guard cases gave three certified skips,
three certified active and six unresolved, including three exact short
members rounded up to equality. This is a constructed panel.

Run `python3 -m pytest -q tests/test_dihedral*.py` and
`bash scripts/ci.sh proofs`. The controlled replay additionally requires
the original receipt digest from separate storage and an unused output
path. In an isolated copy register `pub mod ObservedMargin` in the
module block of roundoff/src/Lib.antt. For each active case run

```sh
python3 -B -m bench.dihedral_margin "$CASE" "$MANIFEST" "$DIGEST" "$MEMBER" \
  --proof roundoff/src/ObservedMargin.antt
(cd roundoff && "$ANTT" report --no-cache src/ObservedMargin.antt)
```

The generated proof uses the recorded four IDs, the input words at
those IDs, all 19 returns and the common threshold. Other table entries
are immaterial. The receipt separately guards against changing the
observations themselves. For each case require acceptance of `certified`,
zero holes, no assumed or skipped dependencies, zero cache reuse and
only the nat extension. This extension is trusted. The checker reports
`clean=false`. Each of the three closed checks loaded 369 modules.

UDR-20261221-FRAME05 retains the component and transfer checks including
the initial tuple errors. FRAME06 retains the first generated declaration
name collision and the corrected replay. FRAME07 retains the asymmetric
refutation, revised controls and three repeated closed proofs. There are
21 distinct targeted proof interventions across the four modules. The
three stored observations provide no call frequency, speed or quality
estimate.
