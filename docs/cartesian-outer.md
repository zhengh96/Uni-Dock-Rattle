# From finite input positions to the external Cartesian sum

[CartesianOuter.external](../roundoff/src/CartesianOuter.antt) covers
the first loop of [Search::cartesian_observed](../physics/src/objective.rs).
Its last write precedes the optional centroid wall. The two finite inputs
hold original site numbers implicitly by position. Ligand coordinates are
the current pose. A zero kind still occupies an index.

[CartesianLigandRows](../roundoff/src/CartesianLigandRows.antt) derives
the mask from the kind words. For each frame it proves the index is in
bounds, the kind is nonzero and its position coincides with the point
used by the model. Conversely every such site occurs. Projection of the
frames yields the exact ordered index sequence with no duplicates. This
matters even when there are no pair events. In 991abe2 a caller could give
an empty mask for a heavy site outside the box. The resulting empty log
satisfied the older conditional theorem while missing a nonzero wall.

## Evidence and hypotheses

1. The caller supplies aligned positions for the two arrays, the receptor
   inclusion and [grid receipts](cartesian-roster-batch.md), including
   per-query domain checks. The grid uses the same pocket as the wall.
   Padded origin and endpoint bounds can fail even for valid unpadded
   walls. For example a low face at −16384 yields an origin at −16392.
2. Each reached frame includes the post-wall accumulator, prepared batch,
   and its dependent journal. The caller supplies its run, the wall receipt,
   the add contract from the preceding frame and the gradient update
   assumptions in `J.Ready`. No second journal is supplied. Transport along
   batch equality preserves the entire packet, including misses.
   [D.Calls](cartesian-typed-external.md) also supplies marked site
   correspondence and classifier postconditions at each hit. The host
   still supplies mark provenance and `m.direction`. A 2 Å pair falsely
   labeled a miss would preserve an unchanged accumulator and satisfy
   `D.Checked` alone. The same journal must satisfy `B.Runs`, which rules
   out that false miss before the reference scan is used.
3. The theorem equates active keys and extracted item IDs to the independent
   ordered reference scan. It returns the imported journal with the frame
   equality and layout. Flattened gradient hits carry exactly the ordered
   search results and energy words in these original frames. The gradient
   projection and the [wall subgradient](cartesian-wall.md) apply under
   their respective local premise sets.
4. The event and word streams share the same state transitions. Given
   [Fits](../roundoff/src/CartesianEnergy.antt) at every included addition,
   the terminal word equals the binary64 left fold. The absolute error
   against the modeled real total is bounded by the sum of each supplied
   operand budget plus 2⁻⁵³ times the prior magnitude bound plus absolute
   input magnitude (both inside the product), plus 2⁻¹⁰⁷⁵ per addition.
   Skipped candidates incur no addition. This does not bound the full
   derivative or substitute for input and direction error estimates.

Host extraction of sites and calls, classification inputs, angular
attachments, remaining objective phases and compiler correctness still
need evidence. A journal indexed by the modeled frames cannot by itself
establish that an arbitrary binary emitted it. CPU time attribution for
a changed binary requires a separate measurement.

## Distinguishing examples

Use a closed box [−1,1]³ with a zero-kind site at index 0 and a heavy
site at index 1 at (2,0,0). Put one receptor carbon at (12,0,0), beyond
the padded plane 9. The parser requires a receptor record. The retained
list is empty. The grid origin is (−9,−9,−9), shape (9,9,9), query
(5,4,4). With incoming zero the wall returns (10,10,0,0).

| Direct rejection | Independent contradiction |
| --- | --- |
| present, included | Shifting the source or mask origin by one loses original position 1. |
| frame_ids | The shifted ID list [2] differs from [1]. |
| covered | A live index 1 cannot be less than zero. |
| align_calls | Under the altered premise use post-wall 0. The y derivative is 0 but the requested sum is 10. |
| align_end | Use post-wall 10 from here on. The terminal state is 10, even with no contacts. |
| align_blocks | The nonzero x derivative belongs to index 1, not 0. |
| align_words | The energy stream is [10] rather than [0]. |
| align_events | The first event ends at 10. |
| external | The linked stream must equal [10]. An empty stream fails before any Fits premise. |
| align_items, align_terms | Instead put the receptor at (0,0,0). One successful external outcome on the resulting batch creates a singleton item and a singleton energy list. Dropping the first batch makes either empty, even for a zero energy. |

The last two projection lemmas accept every dependent journal. The
singleton witness there needs the successful constructor and no
assumption on the numerical energy.

Recheck from the checkout with the pinned Linux tools.

```sh
python3 -m pytest -q tests/test_cartesian_outer.py tests/test_proof_sites.py
python3 - <<'PY'
from pathlib import Path
from scripts.proof_audit import MUTATIONS, mutation
for module, n in (("LigandRows", 4), ("Outer", 8)):
    text = Path("roundoff/src/Cartesian" + module + ".antt").read_text()
    changes = [m for m in MUTATIONS if m[0] == "roundoff" and m[2] in text]
    assert len(changes) == n
    for m in changes:
        print(mutation(*m))
PY
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt check --no-cache src/CartesianOuter.antt)
```

The first six outer controls ran at 991abe2, the two deletions at
6c529a7, and four ligand controls at cf90647. The diagnostic for
`covered` was `TacticRefused`. The other eleven yielded `TypeMismatch`.
Require the final integrated suite before accepting the revision.
