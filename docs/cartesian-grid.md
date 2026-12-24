# Grid completeness and receptor order

The proof concerns the statically retained receptor. Completeness relative to
the raw input also depends on how the pocket was cropped. Run
`bash scripts/ci.sh proofs` to check the specification and its negative cases.

## Conditions and conclusion

The ordered pair key is (ligand index, receptor index). In the tick and
grid functions x is the receptor and y is the ligand, as required by
`physics/src/grid.rs`. The two atom coordinates on an axis share one
stored origin. To apply this proof to a successful lookup, assume all
three coordinates of both atoms and all three origin components satisfy
`Distance.Coordinate` (good binary64 values with magnitude at most 16,384 Å).
The runtime checks relative offsets. A pocket spanning [19999, 20001] Å
on each axis and two sites at (20000, 20000, 20000) Å can satisfy those
checks outside the theorem's absolute domain. Each tick t must satisfy t ≤ val(shifted a o) ≤ t + 1. This closed enclosure includes
the actual nonnegative truncation and allows either endpoint at a tie.
Each axis then loses at most 0.501 tick per atom by
`Distance.quantization_error`. Two ticks of slack suffice.

For a missed window, `Contact.fine_range` implies a gap of at least
8,000,003 ticks on one axis. For a failed raster, `Contact.cell_lower`
links the three rounded integer lower bounds to the original coordinates.
Their integer squared sum is at least 8,000,001². Either rejection
certifies squared separation at least 64 Å². Failed lookup visits the full
retained receptor row and requires no tick premise.

Given the masks, the tick conditions on successful lookups, and a
`CartesianTraversal.Run` for each selected batch, `grid_coverage` proves
equality to the ordered reference list, distinctness, soundness and
completeness under the strict squared cutoff. No caller-supplied
`CartesianRows.Safe` proof remains. The Clip module recovers
the unique one-axis loop index of each in-window, in-shape query and
matches the stored separation formula to the corresponding bound.

## Linear addressing and ordered buckets

The modules in the table have the prefix `CartesianGrid`.

| Module suffix | What to check |
| --- | --- |
| Layout | End ticks give positive dimensions at most 2148. Both products before the size guard fit in 64 bits. Linear addressing stays in range and is injective inside the box. |
| Build | Indexing of the nine entries, split additions in `base + c`, lookup intermediates and byte bounds on the guarded branch. |
| Hits | The unique loop coordinates that write the queried bucket are the three clipped offsets. They exist if and only if the three windows and the padded raster accept. |
| Loops | A left fold over three ascending counted loops has the effect of its only non-idle step, or preserves the prefix if every step is idle. |
| Push | For one receptor occurrence, the observed bucket receives exactly one tail insertion on acceptance, otherwise none. |
| Order | Folding in source order preserves the old prefix and precisely the filtered input order, including repeated occurrences. Failed lookup returns all input positions. |
| Batch | The prepared elements from the bucket match the selected full row. Given the per-row run and input contracts, recorded keys equal the original row filtered by the strict reference cutoff. |

## Small distinguishing cases

Take a common zero origin and zero unused components.

* Receptor 0 and ligand 2⁻²⁰ Å give ticks 0 and 1. The full tick gap
  would overestimate their distance.
* Receptor and ligand at 10 Å coincide. Using 10 Å as the ligand origin
  alone makes the two tick counts differ by 10,000,000.
* Receptor 1 Å and ligand 8.5 Å fall in cells 0 and 4. A +3 high endpoint
  or a half-open loop ending at 4 would lose this 7.5 Å pair.
* Receptor 0 and ligand 10.5 Å fall in cells 0 and 5. An out-of-window
  rejection does not imply an 11 Å lower bound.
* Raster inputs (8,000,001, 0, 0) hit the excluded integer endpoint
  exactly. The squared bound after unit conversion is below 65 Å².
* A single-cell axis clips the origin window to one slot. A receptor in
  cell 4 with shape 9 needs all nine slots, including k = 8.

* All end ticks equal to 4,294,967,295 yield dimensions 2148 cubed.
  Their product exceeds 32 bits before the guard executes.
* With shape (2,2,2), cell (0,1,0) and invalid cell (0,0,2) both map
  to address 2. Both inputs need the shape check.
* With shape (1,1,2), start (0,0,0) and offsets (0,0,1), adding the
  middle offset instead of the final offset sends address 1 to 0.
* Shape (1,1,1) with both ticks at the origin writes one entry per
  receptor. Heavy indices [4,1] must yield [4,1] in that order.
  Repeated indices [4,4] yield two occurrences. Source uniqueness
  requires a separate premise such as the existing masked indices.
* A missed lookup over [4,1] returns [4,1]. A successful lookup at an
  empty bucket returns the empty list.

## Boundary

The nested loops model one arbitrary bucket. The extra address equality
in `writes` describes the observation of the full grid at that address.
It preserves the state when the implementation pushes into a different
bucket. This models separate vectors and successful pushes. It does not
prove object layout, backend lowering, allocation success, allocator
growth, memory separation, or equivalence of the host source to this
model. The byte bounds assume at most 24 bytes per vector header and 8
bytes per source index on the target ABI. The pre-guard product requires 64-bit arithmetic.

The successful path assumes the shape and ticks obtained on the same
grid, valid source indices and valid stored origins. The [cast and
routing proof](cartesian-grid-cast.md) recovers the tick premises
from successful calls and models the success flag. Host execution
and the provenance of the mask remain external. Order and byte bounds are separate lemmas. `observed_row`
quantifies over the actual model batch and a journal satisfying the
existing invocation contracts, with no assumption about accumulated
energy updates across rows.

At exactly 2,000,001 shifted ticks the closed enclosure admits two
integers in adjacent cells. The proof ensures coverage for both choices.
The exact conversion proof now supplies the strict upper endpoint and
range argument, selecting the unique tick. At 65,537 retained receptors the
host must fall back globally. The order theorem uses the chosen branch
and alone cannot predict a candidate count or a runtime.
