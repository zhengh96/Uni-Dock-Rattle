# PEAKDIR02 · resolving a central threefold peak

This exposed synthetic experiment addresses [UDR-R1 R2](research-protocol.md).
Verified Rattle CPU time share is unmeasured. We know the PEAKDIR01
counterexamples at `5f74790`. Run a development preview of
`f8e1099aa2a2497e171739031898d4457aa751fd` and one temporary source
intervention, with the same strain prefix driver. The trial asks whether
using the original four points even at a rounded zero or an already
nonzero slope fixes the peak. A competing explanation is the error
in the half-period itself. Keep that control separate. This plan is
local and prospective for the intervention only.

## Fixed requests

All 146 rows use four distinct sites in order A,B,C,D, one penalty of
unit share, weight 1/2 and twelve zero initial field entries. Use kind 1
and tolerance zero unless stated. Lengths are in Å and angles in radians.
Use the exact binary64 input values.

* Replay all 125 PEAKDIR01 packets. For i = 0…24 put e = i × 2⁻³⁰,
  u = (−5/8 + 3e, 5/4 − e, 5/8 + e), v = (7/8 − 2e, 3/4 + 3e, 7/8 + 5e).
  Set A = −u, B = 0, C = v, D = 2v − u. Keep D.y or replace it by either
  adjacent word or either ordinary offset ±2⁻¹⁶.
* For the 21 controls put A = (0,1,0), B = 0, C = (1,0,0), D = (1,y,z).
  Set y = 1 for the 12 narrow windows. Use tolerance t one word below
  the implementation half-period H = RN(binary64 π / 3). Choose z = 0,
  both signs of 2⁻⁵², 3 × 2⁻⁵³, 2⁻⁵¹ and 2⁻¹⁶, plus the nearest word
  to the real π/3 − t and both its neighbors.
* At y = 2 use both signs of the least positive subnormal z. At y = −1
  use both signs of both neighbors of RN(√3), close to the other peaks.
  Set A.y = y = 2⁻¹⁰ and z = 2⁻⁶⁰ for one weak frame. Finally at
  y = 1, z = 2⁻⁵⁸ test kind 0 and kind 2 separately.

## Decision and limits

Keep the full baseline for comparison. In an isolated export, restrict
the intervention to near-zero kind 1 rows with bounded bond components,
regular axis and safely positive normal dot X. Compute the signed volume
T by `cutoff::orientation` and use its normalized magnitude times axis
length divided by X as the small-angle estimate. Keep its exact side
even when the estimate rounds to zero. Use the low part of π/3 in the
width. Fall back unchanged on inadequate frame margins and unresolved
comparisons. Mark these rows separately even if the answer agrees.
Limit admission to |φ| and reconstructed offset at most 2⁻²⁸. Treat
overlap within 2⁻³² of the larger of width and estimated offset as
unresolved. Retain the all-four finite-write check.

Compute X = (u × v) · (v × w), T = (u × v) · w, V = v · v, b = v × w
on exact rational bonds u = B − A, v = C − B, w = D − C. For X > 0
verify membership in the central sector. Enclose d = atan(r) by
r − r³/3 and r, where r² = VT²/X². Compare directly to the real
width h = π/3 − t including the difference from H − t. Record the
naive represented-width classification separately. The target energy
is max(0,1 − d/h), slope −sign(T)/h inside and zero on the plateau
or at exact coplanarity by convention. D.z is slope × √V b.z/(2 b · b).
For the other peaks check the folded side independently via z² versus 3.
Those cases only test isolation and expose residual risk.

Require correct activity, signs and zeros on resolved central rows.
Require absolute energy error ≤ 2⁻³² and relative rate and D.z errors
≤ 2⁻³² for nonzeros. Check offset against the angle enclosure with
relative allowance 2⁻³² plus one subnormal step. Require unchanged
Jacobian words, complete writes from the reported rate and a byte-identical
reply on ordinary offsets, exclusions and unresolved cases. The 25 cusps
and 50 adjacent perturbations must all resolve. One discrepancy rejects
the corresponding claim. Record all outcomes, including unresolved,
invalid and failed controls. Run once per arm and row after synthetic
tests. No widening, tuning on results, molecular runs or native rebuild.
No incidence, speedup, proof or docking-quality claim follows.
