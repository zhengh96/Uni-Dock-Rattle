# RANKOUTPUT01 · From chain identifiers to final ordinals

## Development protocol

At `4ee557d9` use disclosed synthetic inputs only. The two existing
development probes exercise the initial shortlist and the final ranking
separately. Supply the first returned chain IDs in order to the second
probe with explicit replacements for coordinates and ranking components.
Check full words and IDs against the existing independent exhaustive
mask references for every cyclic input shift and both traversal orders.

Require an eight-chain control with a loss at each of six decisions.
The first cluster suppresses 7. Inner screening removes 0. The pool
cuts 3 before the energy window removes 2. Of [4, 6, 5, 1], the final
sort puts 6 before 5 on a tie, the final cluster suppresses 5 and the
write limit cuts 1. Require [6, 4]. Also test the strict distance
endpoint and a zero-width window. Reject interpreting output ordinals
directly as chain IDs or sorting a pool by chain before stable ranking.

Prove exact conservation of any natural weight attached to chain IDs
across these steps for the internal search model, with refinement
scores, optional inner screening and arbitrary final score reassignment.
Check direct proof failures for altered branch accounting and reindexing.
Keep mismatch logs. No molecular quality, blind panel, native binary or
performance evidence is sought. Verified Rattle CPU time share is unmeasured.

## Ancestry across both rankings

For each occurrence attach an arbitrary nonnegative integer weight
`g(chain)`. A chain indicator measures the multiplicity of that chain,
including after the switch from chain IDs to ordinals. The constant one
counts all rows. The independent requirement is exact conservation for
every such weight.

[RankOutput.ancestry](../roundoff/src/RankOutput.antt) constructs the
[shortlist law](shortlist-tail.md) and proves that the input tally equals
the sum over the following disjoint destinations in order of decision.

| Destination | Decision |
| --- | --- |
| First suppression | Missed the greedy mask on all [search-ranked](score-order.md) chains |
| Outer | Failed the inner box when enabled and at least one representative passed |
| Pool overflow | Eligible zero-based position at least both pool and write limits |
| Wide | Eligible, in capacity and strictly above the rounded energy limit |
| Final suppression | Missed the full greedy mask in the new stable final order |
| Write overflow | Survived that mask but beyond the requested output count |
| Returned | Reached the internal [final selection](final-order.md) |

This is a tally of occurrences, with no assumption that scores, coordinates
or attached weights are distinct. Taking the indicator of any chain proves
that it cannot appear more often than in the input. With distinct starting
IDs a chain gets exactly one destination. An ID absent at entry has zero
weight everywhere under its own indicator. The lookup function in `handoff`
returns an arbitrary fallback on an invalid ordinal. Choosing an absent ID
for that fallback excludes such reads in the output and final loss lists.

The first pass invokes [ScoreOrder.refined](../roundoff/src/ScoreOrder.antt)
on a nonempty input, then `partition` classifies the sorted representatives
after refinement. Eligibility advances the position even when the pose
exceeds the window. To model no refinement, reuse the first scores and
apply `ScoreOrder.unchanged`. In [select](../physics/src/pipeline.rs) the
pool loses its chain fields. `handoff` reindexes this very pool before
the second sort, carrying the chain weight on the original ordinal through
the permutation. `final` uses `FinalOrder.internal` and
`RetentionSelection.prefix` to connect the two final losses to the
actual modeled command, including its shortcuts. For a single requested
pose the full final mask is hypothetical. The host can omit these distance
comparisons, so the final loss reasons describe an equivalent full scan.

The domain inherits both score validity checks, the nonnegative energy
range, the finite final key check and the [RMSD fit](retention-selection.md)
conditions, with the same stored radius and mask count. Each stage needs
its own actual pairing in the correct index space. Binary64 rounding enters
through the existing key, cutoff and range theorems. There is no additional
counting error in the natural-number model. This does not establish the
accuracy of a computed score, atom or pair provenance, host memory moves,
successful placement or finite ring checks, the external or no-search
paths, or downstream output labeling and serialization.

## Checks

The [two probe tests](../tests/test_rank_output.py) passed all 32
shortlist comparisons and 64 final rankings in the Rust development
translation. Each interface used one masked site and a 1 Å radius.
Replacing the final 0.75 Å separation with 1 Å restored chain 5 in
second place. With the original separation, output positions [1, 0]
mean chains [6, 4]. Pre-sorting the pool by ID makes chain 5 win the
tie. These checks transfer IDs between existing production helpers
through a Python driver with synthetic score and coordinate assignments.
They do not execute the intervening refinement and placement operations.
The AnTT witnesses use the concrete tail energies and stable score
ordering, with the illustrative final admission bits supplied explicitly.

Register `pub mod RankOutput` in `roundoff/src/Lib.antt`. From the
repository root, with the pinned checker and development toolchain, run

```sh
python3 -B -m scripts.research skills
python3 -B -m pytest -q tests/test_rank_output.py tests/test_skill_discovery.py \
    tests/test_rank_tie.py tests/test_proof_sites.py tests/test_final_order.py \
    tests/test_shortlist_tail.py
(cd roundoff && "$ANTT" report --no-cache src/RankOutput.antt)
```

The initial missing-module test failed as intended. With the temporary
module registration the original Linux run, which also included the private skill-integrity tests, passed 43 tests. The focused AnTT
report checked all 23 declarations and 211 imports without cache,
using the native natural-number operations and no added assumptions.
Two earlier invocations used directory-only flags with the file report.
Those invocations had no verdict.

Seven mutations gave direct `TypeMismatch` diagnostics. They bypass
the pool lookup, omit the outside rejection, assign overflow to the
wrong row, reject equality in the window witness, reverse the stable
tie, truncate the sorted rows before applying the admission mask or
read ordinal 1 as chain 1. The raw ordinal substitution also fails for
a singleton pool [6] weighted by the indicator of 6. Counting the missed
positions twice in `scan` instead of counting the emitted ones gave
`TacticRefused` and is excluded from these seven. A singleton with a
true bit and unit weight refutes that variant. Full source integration
and the repository-wide proof audit are separate.
