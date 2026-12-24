# Stable priority after rescoring

## FINALORDER01 · synthetic development plan

Verified Rattle CPU time share is unmeasured. This check extends the open
[retention controls](retention-selection.md) at `d64eb1d0`. It uses
synthetic one-site coordinates, supplied score components and arbitrary
distinct tags. It makes no molecular, release or timing claim.

Exercise the private `pipeline::rank_poses` in an isolated copy by appending
a caller. Preserve the production sort, cutoff and truncation. Require
exact output order and all returned coordinate, score component, tag and
key words. The independent comparison uses rounded binary64 sums, stable
numeric priority including the sign of zero, and exhaustive comparison
of conflict-free masks at the requested quota. Test quota zero through
the pool size, permutations of tied rows with inverted labels, a masked
near duplicate, a point on the threshold, cancellation, subnormal
scores, empty input and the external bypass. A bare external call may
use a smaller write limit than the input size to expose truncation.

Change tie handling, omit the bias, regroup the score, truncate before
clustering and sort the external input in separate disposable copies.
Require a concrete response difference for every change. Compare the
complete response, preserve discrepancies and separate Rust development
execution from any later native Rattle evidence. The proof target is
conditional on the represented scores and the final pose comparisons.

## Three different priority decisions

Both [shortlist sorts](../physics/src/search.rs#L265) compare the current
search energy and then the chain ID. The [final pass](../physics/src/pipeline.rs#L121)
has only pose occurrences in pool order. In the search path, copying
coordinates out of the shortlist removes chain IDs. Hydrogen placement
can change coordinates. The caller computes a new pose score and an
effective bias, which already includes the ring term in alignment mode.
The key in the [stable sort](../physics/src/pipeline.rs#L162) is the
following binary64 expression with one rounding at each plus sign.

```text
((intra + inter) + penalty) + bias
```

Lower keys come first under `total_cmp`, so −0 precedes +0. Equal words
preserve the input order at this pass. A previous chain ID or the later
affinity score cannot break that tie. The tail keeps the first member
of each greedy RMSD neighborhood and then applies the write limit.
When writing one pose, clustering cannot change the winner. External
poses bypass both ordering and clustering. The external caller rejects
more supplied poses than the limit and accepts an empty list. A
nonrandomized, zero-step, zero-refinement internal request supplies
one pose. A zero limit is possible only in the private helper controls.

## What is proved

[FinalOrder](../roundoff/src/FinalOrder.antt) uses input ordinals
0 through count−1 to instantiate the secondary numeric key of
`ScoreOrder`. In this use each ordinal denotes a separate occurrence,
including two equal structures. The earlier search scores do not enter
the theorem.

* `guarded` takes the caller's actual finite test on bias plus pose
  score. It proves that exchanging those final two operands yields the
  same IEEE result and a finite fitted sort key. The order inside the
  pose score matters. At 2⁶⁰, −2⁶⁰ and 1, left association gives 1 and
  right association gives 0. The caller's separate finite ring check
  remains an input validation step.
* `internal` derives a sorted permutation of the ordinals and an ordered
  final subsequence. `Ordered` retains both `ScoreOrder.Sorted` for the
  exact keys and `Stable` for represented numeric priority and ordinal
  ties. The same sorted list receives the unique lexicographically
  greatest feasible mask under the quota. `shortcuts` relates the final
  filtering helper to the full scan even for fewer than two rows, a
  quota below two or a disabled radius. `disabled` compares the full
  mask with the feasible all-true alternative when no pair conflicts.
* `external` proves the original list is unchanged when it fits.
  `carried` lifts an ordinal permutation to pairs of ordinals and
  arbitrary attached payloads. `refill` checks the actual score
  expression and a one-atom instance of `RetentionSelection` without
  premises. For tied tags 7, 1, 4 at x = 0, 0.75, 1 Å and radius 1 Å,
  internal quota two returns tags 7 and 4. The threshold is strict.
  External quota three retains all three in that order.

The pairing supplied to `internal` must use the post-placement poses
and the intended atom mask for each original ordinal pair. The
[guarded domain](retention-selection.md) requires a fitted radius of
magnitude at most 8 Å. Nonempty pair lists require fitted coordinates
of magnitude at most 16384 Å and a common represented count from
1 through 8192. Inputs that use the exact fallback outside these bounds
are excluded. The proof establishes order for stored terms. It supplies
no error bound on the physical scoring model. Worker behavior, the
origin of the score components, Rust sorting, payload handling, pose
index reconstruction and later force-field or SDF output remain
outside the formal result. No original chain label can be recovered
from these outputs alone.

## Controls and reproduction

The [adapter](../bench/final_order.rs) passes the four components to
the actual `rank_poses`. A distinct small integer carried as the ring
word identifies each synthetic occurrence. The independent
[reference](../bench/final_order.py) adds exact fractions and rounds
after each operation, retaining −0 for two negative zeros. It passes
these keys to the existing exhaustive mask oracle. The test compares
tag, x coordinate, intra, inter, penalty, bias and final key words in
order. The y and z coordinates are fixed at zero. The adapter supplies
the finite guard for this private call. It does not run the production
construction or validation of the pool.

Run in a disposable worktree with the project Python dependencies,
the pinned Rust compiler and the sibling Rattle toolchain.

```sh
set -eu
python3 -m pytest -q tests/test_final_order.py tests/test_retention_selection.py
work=$(mktemp -d "$PWD/.final-order-XXXXXXXX")
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
for m in ShortlistTail Mask Guarded Encoding Chunks Limits Buffer Band Greedy Carry \
         Bins Expansion Spatial Sphere Reduction Pruning Root Radius Cap Optimization \
         Norm Envelope Distance RetentionSelection ScoreOrder FinalOrder
do
  if [ "$m" = ScoreOrder ]; then
    git show 326c4459:roundoff/src/ScoreOrder.antt > "$work/src/$m.antt"
  else
    cp "roundoff/src/$m.antt" "$work/src/"
  fi
  printf 'pub mod %s\n' "$m" >> "$work/src/Lib.antt"
done
(cd "$work" && "$ANTT" report --declared --no-cache -j 1 src > report.json)
```

The focused AnTT report admitted all 43 declarations in FinalOrder and
571 across its 27 project modules. All 212 reported modules including
dependencies were freshly elaborated and kernel checked, with no holes
or axioms. The trust report includes the pinned `nat` extension and
sets `clean` to false. The report SHA-256 was
`69ff1435eb08b503e79cbdb4a216224a38ccb063ab357648c146c594e824a6b0`.

For each `(declaration, old, new)` in
[MUTATIONS](../tests/test_final_order.py), replace the unique `old`
in a fresh copy of `$work/src/FinalOrder.antt` and rerun the same
command. All eight reports exited 1 with `rejected:user` and a direct
`TypeMismatch` in the named declaration, independent of downstream
failures. A finite score alone cannot guarantee a finite key when
score and bias are both 2¹⁰²³. Other controls remove the bias, reverse
signed zero priority, regroup the sums, bypass internal ordering,
sort external input, truncate before clustering or discard the labels.

The development differential at `3561eed1` matched 182 cases byte for
byte. The five single edits in [VARIANTS](../tests/test_final_order.py)
changed 116, 67, 7, 21 and 4 responses respectively, in listed order.
Each edited program completed normally. Request SHA-256 was
`84df7386faa933ce1155f39a83497ef0bf35ca35138699388e82a629cb16fd1d`.
Response SHA-256 was
`5e264366e03eca98b784a2c48e6d965b730aa12e4cf4922be4270b0d4d1d722f`.
These runs used the Rust development translation.

For a separate native replay, in another disposable copy append a
newline and `bench/final_order.rs` to `physics/src/pipeline.rs`, then
copy [the driver](../bench/final_order.rt) to `enum_probe/src/main.rt`.
Rebuild the affected physics and enumeration programs with the pinned
Rattle toolchain. Supply the resulting executable, its independently
verified SHA-256 and a fresh output path to
`python3 -m bench.final_order PROGRAM SHA256 DEST`. Check the build
provenance separately. A digest alone cannot establish the compiler
or the sources of a binary.

The native replay of `3561eed1` used the executable with SHA-256
`6828622d4e83fd304de300d685f82074fcce9c6dfb49b568fc73463d797b605b`.
The physics and enumeration targets each passed five build stages.
All 182 requests and responses matched the two development digests
above. The first wrapper run (`a`) exited 1 after incorrectly counting
cached actions among 832 records. Run `b` checked the ten command
argument lists and the digest of all 832 records, then exited 1
because the analysis environment lacked the `scripts` import.
Run `c` restored that dependency, rechecked the inputs and all outputs
of the same build and exited 0. Only the unmodified ranking code with
the appended caller was replayed natively. The five edited variants
were tested in the development translation.
