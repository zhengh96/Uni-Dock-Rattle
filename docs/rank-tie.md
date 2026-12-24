# RANKTIE01 · Which representative excluded a pose?

## Development plan

At `380a3808`, extend the open ORDER01 and SHRT01 controls of UDR-R1 R3.
Start after a successful sort of the search chains, before refinement.
Assume distinct chain IDs and valid finite stored scores. Use the
represented RMSD and the comparison domain of RetentionSelection.
Test the following claim independently of the lexicographic optimum.

* A suppressed occurrence has a first earlier representative strictly
  within the radius. Every intervening comparison before that first hit
  misses. Its blocker has no higher numerical score and a strictly smaller
  chain ID if the two binary64 order keys coincide.
* A fresh representative consumes one slot while capacity remains.
  Suppression consumes no slot. Even after all slots have been used, a
  fresh representative may suppress a later pose. Track the full mask
  separately from its cap. Connect the capped mask to the shortlist with
  refinement and inner filtering disabled, before the inclusive window.

Use one masked site per state at 0, 0.75, 1, 0.5, 2 and 2.25 Å by ID,
all energies +0, radius 1 Å. At quota two expect representatives
0, 2 and 4, the first two returned. Pose 3 hits 0 before 2, and 5 hits
the unreturned 4. Changing only energy 1 to −0 should return 1 and 4.
Exercise shuffled arrivals, both quota orders, strict endpoints and their
adjacent words. Require exact agreement of the development host probe with
the independent feasible-mask oracle. Target wrong ordering, later blockers,
lost endpoint representatives and conflation of admission with capacity.
Require a nonempty example in AnTT and direct diagnostic rejections.

This is a synthetic check. It supplies no measured CPU share, efficacy
estimate, blind evaluation, release qualification or new native result.

## What the proof adds

[Search::shortlist](../physics/src/search.rs#L265) orders by
`energy.total_cmp` then chain ID. [Cutoff::representatives](../physics/src/rmsd.rs#L15)
scans earlier representatives in insertion order with `any`. Search
does not record the blocker. The proof specifies the first successful
comparison, which cannot in general be reconstructed from returned IDs.

[RankTie](../roundoff/src/RankTie.antt) uses the existing energy order,
[optimal mask](retention-selection.md) and [tail](shortlist-tail.md).
For a candidate $x$ and an ordered list $H$ of **all** earlier
representatives, define its blocker to be the least position in $H$
with a strict conflict with $x$. A missed comparison is required at
every earlier position. `unique` proves the identity of this blocker.
`Trace` consumes one input, one full admission bit and one cap bit per
step. Its only allowed triples are

| Earlier blocker | Remaining capacity | Full, cap | Next history and capacity |
|---|---|---|---|
| First strict hit | Any | 0, 0 | Unchanged |
| None | Positive | 1, 1 | Append $x$, spend one |
| None | Zero | 1, 0 | Append $x$, stay at zero |

`determined` shows that two such traces with the same initial state and
capacity agree on the entire full mask. No transitivity of conflicts is
required. `explain` derives the trace for the actual modeled sweep from
its optimality at every quota. At a skipped head with no conflict, taking
just that head would win at quota one. At a retained head, alternatives
for the rest correspond to alternatives with that same head and one
extra slot. These arguments reconstruct the prior representative list
without taking any of the earlier blocker identities as inputs.

`ranked` specializes this to [ScoreOrder.sort](score-order.md). It
requires finite representable scores and distinct IDs on the sorted list.
For a nonempty mask with $m$ entries, the conflict is a positive radius
$r$ and a sum of squared differences strictly less than $mr^2$ in Å².
With an empty mask only positivity of the radius matters. The stored
radius must satisfy `Bounded r 8`. The pairing supplied for each pair of
IDs must satisfy `Fit`, including bounded masked coordinates (16384 Å
in magnitude), count at most 8192 and the counter bound for nonempty
masks. Larger fallback domains are outside this claim.

`shortlist` starts with a nonempty sorted list. For no refinement and
no inner box it connects that trace at $k=\max(\mathrm{pool},\mathrm{write})$
to the actual order of operations in `ShortlistTail.run`. The final
list filters the emitted capped mask by the inclusive rounded sum of
the first energy and a nonnegative representable range. This also
handles zero quota in the probe. A cap bit records survival *before*
the energy window. With refinement or inner filtering, only the initial
representative scan and its hypothetical prefixes have these semantics.
The host may re-sort or drop states before its actual truncation.

## Counterexamples and evidence

`witness` fixes arrival order [5, 1, 3, 0, 4, 2] and proves the full
mask and both emitted lists for the six-chain example. `overlap` rules out crediting
chain 2 for suppressing 3 even though it too lies inside the radius.
`polarity` uses a two-state subcase. Chain 1 with −0 has the same
rational energy as chain 0 with +0 and suppresses it. An ID rule on
rational equality would choose the wrong pose.

At `53afa7b9` the Linux development adapter exercised the existing Rust
dialect host. The [feasible-mask oracle](../bench/shortlist_tail.py)
uses exact rational distances. All 720 permutations of each score pattern,
eight quota controls and two adjacent endpoint words agreed on ordered
IDs and the supplied energy and coordinate words. Truncating the input
before clustering gave [0] instead of [0, 2]. This isolated host mutation
does not modify the production tree. The adapter observes output, including
the change in membership, and does not log internal comparisons.

| 1,450 rows | SHA-256 |
|---|---|
| Input | `8e475b76d5c7dd8d1c5f623047b2b9e912ad97bba6b13d3748faf26444298d1f` |
| Oracle and stdout | `6287c17d3242571b76ae2455232ef34e9fed610ed0f1134405dd475817882ecb` |

The isolated Linux check registered `pub mod RankTie` after `ScoreOrder`
in a temporary copy of `roundoff/src/Lib.antt`. The targeted AnTT report
admitted all 55 declarations and checked 209 imported modules without
cache. It reported the native `nat` extension, `clean: false` and no
assumptions. The original run of the three test files, one of them the private
skill-integrity tests, passed all 27 tests.

Twelve direct `TypeMismatch` controls cover substituting the capped mask
for full admission, truncating raw input, using only the pool, forgetting
the cap, denying the first blocker, retaining arrival order, dropping
the strict endpoint, keeping the suppressed candidate, losing the
zero-width window, reversing signed zeros, limiting the emitted list
to one and reversing chain priority. An initial change to the cap inside
the concrete `example` trace produced `ExpectedRecord`, failing the
diagnostic check. This run is excluded. Applying the quota error at
`witness` instead directly contradicts the observed pair of emitted IDs.

```sh
python3 -B -m scripts.research skills
python3 -B -m pytest -q tests/test_rank_tie.py tests/test_shortlist_tail.py tests/test_skill_discovery.py
cd roundoff
"$ANTT" report --no-cache src/RankTie.antt
"$ANTT" print --standalone --no-cache src/RankTie.antt shortlist
```

These commands exercise the targeted checks. Full integration and all
registered mutations require the separate repository proof audit.

The model requires the actual score table, ID permutation, corresponding
masked coordinate pairs and finite words. It does not verify the Rust
sort, array indexing, construction of masks or numerical accuracy of
the scores. The real binary64 words are the inputs to this model.
It makes no assertion about which pose is scientifically preferable
or which representative remains after final [pose ranking](final-order.md).
