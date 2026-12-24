# Priority on both sides of shortlist refinement

## ORDER01 · synthetic control plan

At `2bd6ca34`, independently check that **both** shortlist sorts order by
current binary64 energy with negative zero first, then by ascending chain
ID. Check that only representatives can re-enter the second sort and
that successful refinement keeps each chain attached to its resulting pose.
These open synthetic development checks extend SHRT01. They use neither
a benchmark panel nor a held-out search.

Use one ligand site on the x axis and the wall of a closed unit cube.
Supply all permutations of a four-state list with ties, signed zeros and
multiple quotas. Also cover ordinary negative scores and subnormal scores.
Force pre-clustering competition by varying the radius. Compare fixed
one-step rescoring and free one-step refinement. Use starting abscissae
8, 9, 10 and 11 Å for the free case, including an order reversal and a
new exact tie. Include a shared-start tie from actual zero-step chains.
Probe nonfinite scores at the bare API separately from successful chains.
Keep all diagnostic rows and compare ordered chain, score and abscissa
words exactly. Vary the tie rule and remove the second sort in separate
development copies. Any mismatch invalidates agreement. No quality,
timing or release claim follows from a passing diagnostic.

## What is ordered

At [Search::shortlist](../physics/src/search.rs#L265), the first sort
orders complete states before greedy clustering. Each score is an energy
in the search objective's units. Lower represented energy has priority.
An exact word tie favours the smaller chain index. In particular, a
negative zero beats a positive zero regardless of chain index. True score
ties are reachable. Four unrandomized zero-step chains from the same pose
in ORDER01 have equal energy.

Successful refinement updates the representative poses and energies in
place, then repeats the same comparator on those new scores. It neither
reclusters the updated poses nor reintroduces suppressed states. With
refinement disabled the representatives keep the order from the first
sort. The inner-box choice and energy window apply **after** this step.

[Search::chains](../physics/src/search.rs#L238) partitions unique indices
by worker stride. [Search::chain](../physics/src/search.rs#L200) checks
finite energy in the zero-step case. The other path and refinement
require a successful [minimization](../physics/src/minimize.rs#L64),
which checks initial and accepted energies. The bare shortlist interface
also admits caller-created states. It performs neither a uniqueness
check nor an unconditional energy-finiteness check.

## Mathematical result

[ScoreOrder](../roundoff/src/ScoreOrder.antt) assigns an energy word to
each chain ID separately for the two passes. The comparator specializes
the pinned Rattle `library/core/specs/Numbers/F64/Methods.antt` signed
rank to binary64. Remove the top bit to obtain magnitude bits M. The
integer rank is M on the positive side and −1−M on the negative side.
`cmp` expands the two integer strict tests in
`library/core/specs/Traits/Cmp.antt` and breaks a tie by chain ID.
`cmp_law` proves the result agrees with an unsigned key shifted by 2⁶³.

* `priority` proves that every ordered pair of finite fitted words has
  nondecreasing **exact rational values of the represented energies**.
  If their values agree, the earlier ID is at most the later ID, with
  the sole possible exception of negative zero followed by positive
  zero. `signed_zero` and `tied` check the strict zero preference and
  the ID tie. The proof decodes the binary64 fields, including
  subnormals, as an integer mantissa times 2ᵏ divided by 2¹⁰⁷⁴.
  It proves strict magnitude growth across adjacent exponent bins.
* `ranked` constructs a permutation ordered against **all** later IDs.
  `scheduling` gives the same ID sequence for every permutation of the
  input with fixed scores. `unique` shows that any sorted permutation
  agrees with the reference insertion sort. This identifies the
  specification without prescribing the host sorting algorithm.
* `refined` takes a nonempty list, finite fitted scores for its IDs,
  a decidable pre-refinement conflict relation, finite fitted updated
  scores on the actual emitted representatives, and the nonnegative
  finite range from [ShortlistTail](../roundoff/src/ShortlistTail.antt).
  The conflict decisions may be instantiated with
  [RetentionSelection.judge](../roundoff/src/RetentionSelection.antt)
  under its radius and pair conditions. It proves the first energy
  order, greedy priority `R.Best` for each capped prefix, the second
  energy order on exactly those emitted IDs, and the tail's `S.Law`.
  Its window anchor minimizes updated energy over **all eligible
  representatives**, even those beyond the write quota. A suppressed
  pose cannot win by receiving a hypothetical better refined score.
  `unchanged` proves that filtering by the representative mask preserves
  order when refinement is disabled.

The error budget is zero for ordering the supplied binary64 words. No
bound on their deviation from an ideal physical objective follows.
The proof uses the IEEE and integer definitions and a transcription of
the comparator. A direct import of `CoreSpec.Numbers.F64.Methods` in this
standalone project stopped at the missing `RattleAssertions` dependency
of `CoreSpec.Unsafe.Memory`. Equivalence to that library source is
reviewed manually. The chain-to-state map assumes one state per ID, with
a fixed successful result for each evaluated chain. Equal IDs with
different payloads are outside that model. Host permutation and payload
preservation, worker execution, RMSD inputs, minimizer success, refined
scores, centroid bits and later output ranking remain separate obligations.

## Executable checks

The [Rattle driver](../bench/score_order.rt) uses a one-site ligand and
an empty receptor with a closed [−1,1]³ Å box. It calls the actual
`Search::shortlist` and uses `Search::chain` for the free and shared-start
cases. The [independent reference](../bench/score_order.py) sorts by
numeric energy, sign and ID. It enumerates masks in preference order with
rational pair distances for these exactly represented site separations.
It uses the linear wall function directly. The supplied free starts are
8–11 Å. The accepted full step is −10 Å on x. Both the initial and final
scores and coordinates in these controls are exactly representable.

For starts 8 and 10 Å, energies 70 and 90 become 10 and 0. At zero
radius and quota one the second chain wins. At radius 3 Å the first
chain suppresses it before refinement. `reversal` checks the no-conflict
case on the same score maps and the stale-order alternative in AnTT.
The proof assumes the maps. The driver obtains them by actual evaluations.
Other starts of 9, 10 and 11 Å refine to a three-way tie.
Reversing the initial ID tie, omitting the second sort, or omitting only
its ID tie each causes a mismatch in a separate development copy.

**UDR-20261221-ORDER01** used driver revision `b9d785a4`. The five-stage
native Rattle driver rebuild reused verified dependencies after comparing
kernel, gaussian, physics and enum_probe sources with `b7f65fc`.
Both development and native runs exited successfully and matched all
202 expected responses byte for byte. There were 195 finite successful
cases, five manually supplied exceptional cases, one expected refinement
failure and one expected chain failure before shortlist. Values below
are SHA-256 digests.

| Object | Digest |
| --- | --- |
| Native driver | `57006722f7abbb0f36cf8b1e9e1d6532899c162cb4e75d012f530137b941ccf2` |
| Development driver | `92769b44c6dd5dff9354696f07ba0c0aa1be483b26d587ae1b70f232c87c09f3` |
| Request | `6dd441fbd1b31fa5a6fcc286d29a79da1c862b68d00bc9a79c68bc9d9ac60b9d` |
| Response | `aed150d6798a38b3e77d618128a329bacd3b36f0a4dd8db846c660ae547f1644` |

A negative quiet NaN before a finite score makes the bound NaN and
leaves an empty successful list. A lone positive infinity survives
its infinite bound. These raw calls are outside the finite theorem.
The probe exercises one quiet NaN per sign and no payload ordering.
It exercises no full docking protocol, native release build, benchmark
or CPU attribution measurement.

## Verification and replay

A fresh standalone AnTT report accepted 64 declarations with 208
dependency modules. The checker reported zero holes, no added trust
assumptions or cache reuse and only the `nat` extension. Twelve
single-source changes were checked independently with the cache off.
Each caused a semantic rejection at the intended declaration, without
an unadmitted dependency for that rejection.

| Target | Change | Direct outcome |
| --- | --- | --- |
| `scaled_lt` | Allow a normalized mantissa one below the limit | NoProofFound |
| `cmp_law` | Reverse the ID tie | NoProofFound |
| `priority` | Reverse the energy inequality | TypeMismatch |
| `placed` | Drop an ID on insertion behind a better score | TypeMismatch |
| `scheduling` | Equate sorted and arbitrary arrivals | TypeMismatch |
| `refined` | Reuse stale scores, bypass representative emission, or count ineligible competitors | TypeMismatch ×3 |
| `unchanged` | Omit initial sorting | TypeMismatch |
| `reversal` | Omit final sorting | TypeMismatch |
| `tied` | Swap the signed-zero preference or retain reversed exact ties | TypeMismatch ×2 |

These diagnostics establish rejection by the current proofs. Direct
counterexamples help interpret the results. For the first change,
(k,m) = (0,2⁵³−2) and (j,n) = (1,2⁵²−1) have strictly increasing field
codes and identical scaled magnitudes. The second pair violates the
actual hidden-bit lower bound. A radius of 3 Å in the 8/10 example
distinguishes preselection from rescoring all candidates. A theorem
about rescoring all candidates could be proved with different premises,
but would apply to a different workflow. With a box hit only at the
higher-scoring representative, the eligible anchor need not minimize
over ineligible IDs.

The focused run used `pub mod ScoreOrder` after `pub mod ShortlistTail`
in an exported project, and loaded the 12 mutations into the audit
registry in memory. In the original run 41 tests passed across this module, shortlist
tail, retention, proof sites and the private skill-integrity tests. Register the module and
its controls in the common checks at integration. From the project root
with the pinned toolchain and a freshly named output directory, run

```sh
python3 -B -m pytest -q tests/test_score_order.py tests/test_shortlist_tail.py tests/test_retention_selection.py tests/test_proof_sites.py tests/test_skill_discovery.py
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt report --no-cache src/ScoreOrder.antt)
python3 -B -m bench.score_order "$PROGRAM" "$PROGRAM_SHA256" "$NEW_DIR"
```

The last command expects the built driver and an independently recorded
executable digest. It saves the request, expected result, response,
standard error and exit code. The tests compile temporary development
copies with the Rust dialect preview. The full project proof audit and
release packaging remain integration checks.
