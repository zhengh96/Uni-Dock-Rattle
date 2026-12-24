# When does the static receptor crop preserve every contact?

For a given ligand site, [CartesianCrop.uncropped](../roundoff/src/CartesianCrop.antt)
proves equality of two ordered lists of index pairs at the strict 8 Å cutoff.
One scan uses the rounded pocket mask. The reference scans every receptor
entry with nonzero kind in the original order. The reference needs no pocket,
grid or acceptance bits. The result allows sites beyond a box face under a
checkable condition on the receptor.

## Conditions in Å

On each axis write `l,h` for the stored low and high box coordinates, with
`l < h` and magnitudes at most 16,384. The proof takes finite binary64
coordinates satisfying `Good` and compares their represented rational values.
For a reference target `z`, displaced reference `c`, and ligand coordinate
`x`, the caller supplies the following bounds (`Window`).

```text
|c − z| ≤ δ                 |x − c| ≤ ρ
l − g + ρ + δ ≤ z           z + ρ + δ ≤ h + g           g ≥ 0
```

Here `ρ` bounds the actual site extent around the displaced reference.
A radius of gyration or a soft center restraint alone cannot provide that
bound. `extent` derives `l − g ≤ x ≤ h + g`. The separate `Screen` predicate
checks each nonzero receptor's coordinate `y` against **both** open exterior
bands on that axis. No such coordinate may lie in

```text
(l − 8 − g, l − 8)    or    (h + 8, h + 8 + g).
```

The endpoints here use exact rational arithmetic on the box words.
`automatic` discharges this check at zero gap. At positive gap the condition
can be conservative because it ignores separation in the other two axes.
A failed screen alone cannot diagnose a lost contact.

A contact with exact squared distance below 64 Å² has every coordinate
difference strictly below 8 Å. Thus a coordinate on or beyond either outer
band endpoint cannot contact the ligand. The remaining candidates must satisfy
`l − 8 ≤ y ≤ h + 8`. By monotonicity of rounding and exact re-rounding of
represented `y`, `rounded` proves `fl(l − 8) ≤ y ≤ fl(h + 8)` and finiteness
of the two padded planes. This handles inward rounding without assuming an
exact padding operation. `axis` reuses `CartesianPocketMask.pocket_closed`
for the comparisons in [score.rs](../physics/src/score.rs).

## What reaches the row traversal

`retained` combines three axes. `uncropped` takes `Fits`, `Screen` and
`CartesianRoster.Aligned` on a single receptor input list. It preserves
source indices, including distinct entries at coincident points.
`observed` composes that result with `CartesianRoster.contact_row` for the
same input, pocket and ligand index. It requires the short-circuit
`CartesianPocketMask.Calls` and `CartesianGridSource.Checked` receipts,
including the grid's own domain conditions on attempted readings.
For successful grid use or modeled fallback it gives a distinct, in-bounds
candidate row and equates the visited keys of **any conforming traversal**
to the full strict scan. The incoming energy can vary.

The input roster must enumerate the original receptor and agree with the
model. The caller still owes those identities, a valid traversal journal
and the pose bounds for every relevant site at each evaluation.
This theorem does not prove that the host supplies these facts.
[Input preparation](../physics/src/input.rs) also passes the inclusion mask
to receptor site construction. Equality of contact indices alone says
nothing about identical atom parameters, energy, derivatives or search
results if preparation changes. The [TYK2 plane discrepancy](crop-replay.md)
uses different precision conventions and remains a separate compatibility
question. No datasets or native runs enter these synthetic checks.

## Discriminating cases

* In a box with x limits `[−1,1]`, ligand sites at ±2 have mean zero.
  The receptor at 9.5 is 7.5 Å from the right site and fails the crop.
  `escape` proves this failure and the violation of the unit-gap screen.
* At limits ±2⁻⁵¹ the padded planes round inward to ±8. A ligand on the
  corresponding face strictly contacts a receptor on the rounded plane.
  `inward` checks both signed cases. An open comparison loses these hits.
* `feasible` and `nonempty` use `z = 0, c = δ = 1/4, ρ = 7/4, g = 1` on x,
  with zero excursions on y and z. At x = 2 the cropped roster keeps indices
  0 and 3 at 9. Index 1 has kind zero. Index 2 at 10 is exactly 8 Å away
  and can be discarded. The full nonzero roster is [0, 2, 3]. Both strict
  scans yield [(0, 0), (0, 3)]. This witness includes the pocket calls.
  The grid and traversal receipts remain conditional in `observed`.
* The [rational regression](../tests/test_cartesian_crop.py) places a
  receptor at the successor of 9 and moves the ligand one receptor spacing
  plus one ligand spacing past 1. Omitting the drift term permits a lost
  contact even with zero gap.

## Recheck

Use the pinned AnTT toolchain and a disposable export of this revision.
The shared module header registers `CartesianCrop`.
Set `ANTT` to the absolute checker path.

```sh
python3 -B -m pytest -q tests/test_cartesian_crop.py tests/test_proof_sites.py
(cd roundoff && "$ANTT" report --no-cache src/CartesianCrop.antt) > crop-report.json
```

The shared proof audit includes the six `MUTATIONS` checked by the test file.
Apply each unique substitution to the original module in isolation. Require
exit 1, `rejected:user` and a direct error in the named declaration with
no unadmitted dependency. The no-cache review on the `bddc28f4` base accepted
43 declarations with no holes and only the `nat` native extension. Each of
`extent`, `retained`, `uncropped`, `inward`, `escape` and `nonempty` rejected
its designated change with `TypeMismatch`. These checks cover this module
and its imports. Full integration, CPU coverage and docking quality remain
separate evaluations.

On the integrated `5f709237` baseline the extended module passed the
uncached audit, 42 targeted tests and the same six rejection checks.
In particular, the rejection of a proof that projects a field from
`Screen p s []` only exposes a type error in that proof. The additional
`empty_screen_refuted` theorem negates the weakened universal statement
itself. It maps the two selected lists to their nonemptiness bits on
the missed-contact example and derives a contradiction.
