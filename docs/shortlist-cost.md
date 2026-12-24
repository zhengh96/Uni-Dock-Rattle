# Bounding the first representative scan

## COST01 plan · synthetic development control

Verified Rattle CPU time share is unmeasured. This is a work-count test
at `d64eb1d0` under UDR-R1 revision 1, with open synthetic inputs. Existing
retention controls and the wall-score reversal are known. No withheld data,
docking run or elapsed-time claim is involved.

The [shortlist](../physics/src/search.rs#L265) clusters after sorting.
Without refinement and without an inner pocket, only the first
`q = max(pool, write)` representatives can affect the returned list.
Test a private patch which stops after selecting q representatives in
that case. Require 0 < q < input length, and verify the mask fits every
coordinate array before bypassing any distance tests. Keep the ordinary
path otherwise. Keep the comparison and energy-window arithmetic intact.

Freeze the following controls before changing the scan.

* Supply 64 one-site poses at x = 2i Å, x = i Å, and x = 0 Å,
  radius 1 Å, quota 10. Count similarity calls, squared separation calls,
  exact comparisons and refinements directly in the development sources.
  Predict 2,016 to 45 similarity calls for the separated and boundary
  lists, 63 to 63 for the collapsed list. Expect 63 exact decisions to
  become 9 on the boundary. Count new shape checks and the cost of
  testing the quota, including cases without savings.
* Also test zero radius, empty and repeated masks, an out-of-domain
  radius, signed zero, nonfinite words at the raw interface, both quota
  orders, zero quota, no states and no truncation. Check a suppressed
  member followed by a replacement. Preserve the caller's original
  outcome for a malformed mask and for a failed later refinement.
* With quota one, include a later inside pose, a post-refinement
  rank reversal and a late nonfinite refinement. Remove the guards
  deliberately in a third, diagnostic copy. Require an observable error
  for each unsafe shortcut and for treating the write limit as the pool.

Only compare fresh development builds of the same sources and driver on
one CPU. Compare ordered chain IDs, all public pose words and score words,
empty results, optimization failure and the malformed-mask exception.
Require exact agreement with baseline in every safe-patch case, identical
refinement counts and no extra similarity calls. A mismatch, a masked
failure, a missed adverse control or a missing record blocks adoption.
Retain all results. A pass supports a narrower work bound only. No
production change follows without native checks and larger paired
workload and timing evidence.


## Supplementary check after the first work counts

After measuring the three COST01 arms, use a fresh private copy and the
unchanged SHRT01 regressions to compare the uninstrumented patch to the
independent 271-case oracle. Require the existing request and output
digests and its intentional energy-bound mutation to hold. This is
retrospective regression coverage of exposed cases.

The first 20 cases assign state scores directly. Supplement them with
the known wall reversal, taking both energies from actual zero-step
chains at 8 and 10 Å before one free refinement step. Require the
guarded path to return chain 1 at x = 0 Å with energy 0, and the unsafe
path to return chain 0 at x = −2 Å with energy 10. This is a known
counterexample, outside the original 20-case count table.


## Result and decision

**Keep the patch experimental.** In the eligible sparse example it
eliminated 1,971 of 2,016 calls to `Cutoff::similar`. It saved no calls
when all 64 states were close to the first. For the default
`refine_steps=5` in [ud2/config.py](../ud2/config.py#L128) it saves no
comparisons at all. It can apply to `mc` and `screen` with zero
refinement when the box and quota conditions also hold. The ordinary
`randomize` configuration requests all chains. COST01 measures no
docking throughput or quality.

The [experiment](../bench/shortlist_cost.py) applies a
[separate patch](../bench/shortlist_cost.patch) in a fresh directory.
Its [driver](../bench/shortlist_cost.rs) calls the actual
`Search::shortlist` through the development Rust preview. Atomic
counters observe entries to `similar`, masked squared-distance
evaluations, exact fallback, refinement, shape tests, representative
pushes and quota tests. No clocks are compared.

| Fixture | Similarity calls, full → bounded | Separations, full → bounded | Exact calls, full → bounded | New length checks | New quota tests |
| --- | ---: | ---: | ---: | ---: | ---: |
| 64 poses, spacing 2 Å | 2016 → 45 | 2016 → 45 | 0 → 0 | 64 | 10 |
| 64 poses, spacing 1 Å | 2016 → 45 | 2016 → 45 | 63 → 9 | 64 | 10 |
| 64 coincident poses | 63 → 63 | 63 → 63 | 0 → 0 | 64 | 1 |
| Positions 0, 0.5, 1, 4 Å, quota 2 | 4 → 2 | 4 → 2 | 1 → 1 | 4 | 2 |
| Four poses, radius −0 Å, quota 2 | 6 → 1 | 0 → 0 | 0 → 0 | 4 | 2 |
| Two poses with a late refinement failure | 1 → 1 | 0 → 0 | 1 → 1 | 0 | 2 |

With n distinct, mutually separated poses, the full greedy traversal
checks n(n−1)/2 pairs. Stopping at q representatives checks q(q−1)/2.
The refill example rejects 0.5 Å, then compares 1 Å to 0 Å and retains
it at equality. Stopping after q *inputs* would lose the second result.
When all later poses are rejected the full scan already takes n−1
comparisons. The patch then adds a scan of the mask for its maximum,
up to n length tests and a quota check per retained pose. Even the
uncapped path contains a limit test after each push in this source.
A smaller count of cheap radius-zero calls alone gives no evidence of
lower cost. The first sort and all required optimizer calls remain.

### Why the guard matters

The original scan appends representatives and never revises them.
Induction over the shared prefix gives identical decisions and payloads
until the q-th admission. The remaining scan could only append more
states. [RetentionSelection.prefix](../roundoff/src/RetentionSelection.antt#L205)
relates the capped mask to the corresponding output prefix. It does
not prove the new host control flow. With no inner box or refinement,
the bound still uses the same first score and binary64 addition, and the
same ordered prefix passes through the original inclusive filter. This
argument requires no finite-score approximation and also preserves
`None` versus a successful empty vector.

The shape guard protects direct callers with malformed state arrays.
For valid indices every distance decision is local to the pair. The
[exact path](../physics/src/cutoff.rs#L158) rejects nonfinite data and
has bounded integer carries. On this 64-bit target a valid index slice
has fewer than 2⁶⁰ entries. Even 117 × 2⁵² per entry sums to less than
2¹¹⁹ before carrying in signed 128 bits. For empty masks and nonpositive
radii the dedicated tests remain. If any coordinate array is too short,
the original traversal decides if and when it actually indexes it. The
guard is conservative and does not turn a possibly unvisited index into
a new rejection.

The deliberately unsafe arm always caps at a positive write count,
ignoring the other guards. The following cases distinguish the rules.

* The only inner-box hit is the second state. Without scanning it,
  fallback chooses the first state instead.
* At write 1 and pool 3, stopping at write 1 returns only one of
  three requested representatives.
* Both an invalid mask and a truncated last coordinate array cause
  index failures in the full and guarded runs. Early stopping hides both.
* A later overflow during fixed refinement returns `None` in the
  original and guarded copies. The unsafe arm returns a successful pose.
  This is a synthetic raw state with an assigned initial score.
* The two real zero-step calls, each with its own one-site starting
  pose, returned energies 70 and 90. Free refinement switched the winner
  to chain 1 at 0 Å. The early cap returned chain 0 at −2 Å. These calls
  do not model how a common starting pose is randomized.

### Evidence and replay

All 20 original and the additional chain case matched the full traversal
in the guarded build, including ordered public state words or failure,
and equal refinement counts. The first 20 records matched their earlier
streams in all three arms. The two expected indexing panics were caught
only by the driver and identified by source and bounds messages. The
[tests](../tests/test_shortlist_cost.py) passed four checks. In a separate
uninstrumented development copy, all five existing
[SHRT01 tests](../tests/test_shortlist_tail.py) passed, including the
271-case output digest and rejection of an exclusive bound. This
experiment did not build or run a native Rattle package.

| COST01 object | SHA-256 |
| --- | --- |
| Patch | `1bd0bd2cebf52f3c502b33b28dcb340d7c902bed126a26a0f54d80dbccdf3bcc` |
| Baseline 21-case stream | `dd40b5d957d0b5808aa4374952dcdf23c17b1545bf45619dbd9d9d2af4e292bc` |
| Guarded stream | `06f96dfd444a46b8bdfa9b3fc10db9b92c296dfe4b0bfcd524855aa24e500e9a` |
| Unsafe stream | `019208546c3ff691f0af8ee8f466a0ba3ff6d9329aeb1d866c919c849e3b5ffc` |
| Patched SHRT01 output | `8be384bb9c812656d5cf54143fa287a31c9dfd5c6e38592f88654df7877b0766` |

The streams include counters, so the first two digests differ. Use Linux
x86-64, Python 3.12, the pinned nightly rustc and Git. From a clean
checkout of this experiment set `NEW_DIR` to a fresh path outside any
Git worktree. The replay saves
source hashes, compiler and execution commands, binaries, exit statuses
and both streams per arm. The following secondary check applies the
patch only to the exported copy.

```sh
python3 -B -m bench.shortlist_cost "$NEW_DIR"
python3 -B -m pytest -q tests/test_shortlist_cost.py
mkdir "$NEW_DIR/secondary"
git archive HEAD physics/src kernel/src gaussian/src bench/dev_search.rs \
    bench/shortlist_tail.py bench/shortlist_tail.rt bench/shortlist_cost.patch \
    scripts/dev_dialect.py tests/test_shortlist_tail.py roundoff/src/ShortlistTail.antt \
    | tar -x -C "$NEW_DIR/secondary"
(cd "$NEW_DIR/secondary" && git apply bench/shortlist_cost.patch && \
    python3 -B -m pytest -q tests/test_shortlist_tail.py)
```

The scope is the returned shortlist, its observable failures and direct
work counts under ordinary nontrapping floating point. Heap capacity,
allocation exhaustion, stack limits, floating-point status flags and
downstream output rescoring are outside that guarantee. The tests do not
measure production workloads, prove an end-to-end sort or cover all
possible state words.
