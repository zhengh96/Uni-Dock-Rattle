# Shortlist after clustering and optional refinement

## SHRT01 · synthetic diagnostic plan

Base `25be0121`. This is an open development control for the retention
decision in UDR-R1 R3. It uses no benchmark molecules. Check the existing
`Search::shortlist` on supplied finite scores, with no refinement. Supply
two heavy sites on the x axis and one excluded site at 8 Å. Use a closed
inner cube from −1 to 1 Å when enabled. Use atom zero as the cluster mask.
Before observing probe results, include all 16 inside/outside patterns for
four states, box enabled and disabled, two score windows and four
(pool, write) combinations. Add targeted ties, one-ulp neighbors, zero
quota and empty input as API controls, positive overflow and a positive
clustering radius that suppresses the only nearby inside state.

Require ordered equality of returned chain IDs and all supplied varying
binary64 words against a separate oracle. Check `None` separately from a
present empty vector. Require rejection of strict score comparison in an
isolated development copy. Keep stdout, stderr, exit and expected lines.
A failed check invalidates agreement. Never drop a case or infer pose
quality or speed. The Rust preview and the Rattle binary are separate
checks. The AnTT scope begins with the ordered representatives and the
box bits, after any successful refinement. It must cover both pool
limits, no-hit fallback, the first eligible anchor and inclusive rounded
score comparison.

## Selection law

[Search::shortlist](../physics/src/search.rs#L265) sorts by stored energy
and chain, finds representatives, and optionally refines and re-sorts
them. The input to [ShortlistTail.selection](../roundoff/src/ShortlistTail.antt)
is the resulting list of occurrence keys, a stored score per key and a
Boolean box test per key. Use distinct keys for distinguishable states.
The key order alone determines priority. The theorem also works on
unsorted lists. For the host order the first eligible score is minimal.

* With an enabled box and a hit anywhere in this list, only hits qualify.
  Otherwise every occurrence qualifies. `policy` supplies this alternative,
  the earliest qualifying key and the stable filtered list. Disabled boxes
  do not require any particular value of the hypothetical test.
* Start counting from zero among qualifying occurrences only. A qualifying
  occurrence at rank `i` must appear exactly in sequence if
  `(i < pool or i < write)` and its stored score is at most the first
  qualifying score plus the range rounded to nearest, ties to even.
  `expected` expresses this rule in a single pass over the **original**
  ordered representatives. It advances the rank even on a failed score
  test. `ranks` relates it to truncating the filtered list at the maximum
  of the two quotas and then retaining by energy. This preserves order and
  multiplicity, without assuming monotone scores or a precomputed rank.
* `window` relates the IEEE comparison against the binary64 addition to
  a rational comparison against `fl` of the exact sum in search-score
  units. Its exponents have no upper cap. For sums above the greatest
  finite word, the hardware model can still round down to that word or
  produce positive infinity. In either case the comparison agrees for
  every finite representable input score. There is no finite-bound premise.
  All scores and the nonnegative range must be finite binary64 words.
  Signed zeros are permitted. No tolerance replaces the inclusive comparison.
* `anchor` proves that the first qualifying score passes its own cutoff.
  `selection` combines these facts and `survives` to give the entire output
  and, with a positive quota, the identity of its head. Empty input gives
  `None`. Nonempty input with two zero quotas gives `Some([])`. Only the
  diagnostic explores those two cases. The
  [schedule parser](../physics/src/pipeline.rs#L58) requires positive
  `write` and at least one chain.

With refinement disabled, `clustered` composes this law with
[RetentionSelection](../roundoff/src/RetentionSelection.antt).
The same uncapped greedy mask yields the optimal allowed prefix under
each clustering quota and supplies the complete representative list to
the box filter. It uses the existing `Bounded radius 8` and `Fit`
conditions on every supplied pair. For a nonempty atom mask the latter
requires represented coordinates within 16384 Å in magnitude and an
exact represented count from 1 through 8192. Supplying the proper pairing
and the membership bits for the same poses remains a caller obligation.

## Distinguishing cases

* With scores 0, 1, 2, 3, only the last three inside and range 1,
  `boundary` returns keys [1, 2] for (0, 2), (2, 1) or (4, 1) and
  [1] for (1, 1). Changing the anchor to key 0, comparing strictly or
  spending a slot on key 0 loses key 2. `fallback` fixes the disabled
  and all-outside results separately.
* `midpoint` uses anchor 1 + 2⁻⁵², range 2⁻⁵³ and candidate 1 + 2⁻⁵¹.
  The latter exceeds the exact sum but equals its rounded value. One
  representable step below this range fails the comparison in the probe.
* `suppressed` uses two poses with coincident masked atoms at radius
  1 Å. Pose 0 lies outside and suppresses inside pose 1. The surviving
  list has no hit so the answer is [0]. Screening the raw list gives
  [1]. The proof uses `Best` to force the emitted representative.
  A separate development caller test uses x coordinates (0, 2.5) and
  (0, 0) Å for the heavy sites. This two-pose case extends the initial
  controls and is outside the fixed native batch.

## Execution evidence

The [driver](../bench/shortlist_tail.rt) is a Rust-dialect program linked
to `physics`. It supplies synthetic states before the real ordering,
representative and inner-box code. Its input contains no expected answer.
The [oracle](../bench/shortlist_tail.py) enumerates compatible masks by
priority using rational distances, simulates the two-site accumulated
centroid and compares by eligible position. It uses a rational score sum
with one binary64 conversion and handles positive overflow. The tests
pin both streams. All 271 lines matched in the development preview and
in the independent native run for driver commit `9431b45b`. Changing
`s.energy <= bound` to `s.energy < bound` in a private development copy
failed comparison.

The native build record **UDR-20261221-SHORTLISTTAIL01** checks source
identity for kernel, gaussian, physics and enum_probe against `b7f65fc`
and verifies five physics artifact digests. The build reused these
dependencies and replayed five stages with the temporary enumeration
entry replaced by the driver. SHA-256 identifiers are listed below.

| Object | SHA-256 |
| --- | --- |
| Rattle compiler | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Native driver | `e81a7e354c88e34efc5a9f189a27721a6f577cfc2b6fde80c87de44d450fc3c1` |
| Request | `4e8b24835711da5bc741504ebeffbfd1c527e9831729a300f7ef08c034362b49` |
| Ordered response | `8be384bb9c812656d5cf54143fa287a31c9dfd5c6e38592f88654df7877b0766` |

The isolated AnTT run checked 52 declarations with 207 dependency modules
and only the trusted `nat` extension. The report lists zero holes and no
added assumptions. Eleven single-source variants failed directly in the
target declaration. Nine produced `TypeMismatch`. Requiring both rank
tests produced `RewriteNoOccurrence`, and allowing two empty quotas in
`survives` produced `TacticRefused`. The diagnostics alone cannot show
the statements false. The closed examples distinguish the changed rules.
In particular, rank 0 passes quotas (0, 2) despite failing the first test,
and the head cannot survive quotas (0, 0). The other controls change
the exact-sum comparison, the midpoint, fallback, box enablement, anchor,
rank advancement on an ineligible key, either single quota or the
suppressed-hit result.

The focused checks used `pub mod ShortlistTail` after
`pub mod RetentionSelection` in the exported roundoff project. Integration
registers this module and its mutations in the common checks. From the
repository root use a new output directory and the independently recorded
binary digest for the native command.

```sh
python3 -B -m pytest -q tests/test_shortlist_tail.py tests/test_retention_selection.py
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt report --no-cache src/ShortlistTail.antt)
python3 -B -m bench.shortlist_tail "$PROGRAM" "$PROGRAM_SHA256" "$NEW_DIR"
```

The mathematical result does not prove sorting, refinement, generation
of centroid test bits, Rust container operations, equality of a live
execution to the list model, or the later ranking pass. The native
diagnostic does not exercise refinement or the full release package.
Verified Rattle CPU time share is unmeasured. No docking or quality
workload was used here.
