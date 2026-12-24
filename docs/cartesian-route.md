# Grid routing and the receptor roster

Run `bash scripts/ci.sh proofs` for the full proof and mutation audit.

## Inputs and composition

* `CartesianGridRead.source m pocket cast n` derives the stored origin,
  padded endpoint and optional readings from the binary64 coordinates.
  The receiver index must be less than the host xyz length n. Each axis
  compares the scaled word against 0 and 4294967295, then uses the shifted
  word for the cast. The optional values are pure, so evaluating an unused
  branch has no effect in this model.
* `CartesianGridRoute.build_iff` characterizes a usable table by the
  endpoint conversion, the volume and list limits and successful in-shape
  readings of **all** retained sites. `found_iff` adds only the current
  query conversion and in-shape check. The found flag never depends on
  bucket length. Its input roster is fixed when constructing the layout.
* `CartesianGridFallback.bad_receptor` covers a late failure, even after
  earlier pushes. `bad_query` applies to one query only. `empty_hit`
  distinguishes a successful empty bucket from failure. The 65,536
  size bound requires successful construction and cannot be applied
  to a failed table's full-scan fallback.
* Use `CartesianGridRead.evidence m pocket cast n js i law domain`
  for the conversion input of `CartesianGridObserved.routed`.
  `routed` returns the batch identity and observed active order by using
  the existing loop and omission proofs. Active order applies to a
  `T.Journal` with a `T.Run` for that batch. The theorem derives the
  lookup and exclusion conditions from the input model.
* For atom records `(kind, contains_receptor)`, take
  `js = CartesianGridMask.heavy atoms`. `positions` proves the one-pass
  append equals original mask indices. `bucket_distinct` establishes
  uniqueness for this roster. `observed_mask` converts the observed row
  directly to the strict reference selected from those indices. Generic
  grid lists still preserve input repetitions.

## Boundaries

The host supplies the binary64 source words, original array lengths, kinds
and the link to the executed calls. [CartesianPocketMask](cartesian-pocket-mask.md)
derives the mask from those calls, including short circuits and kind zero.
The geometry domain requires the stored origin, query coordinates and
retained receptor coordinates to be finite binary64 values bounded by
16,384 Å on successful lookups. This domain is conditional on the source
and is not implied by a successful range check. No such geometry is needed
to infer that failure returns the entire input roster.

[CartesianGridCast.law](cartesian-grid-cast.md) supplies `CastLaw` for
the Rattle conversion. `CartesianGridConcrete.reading` consumes the
executable kernels' two tuples for each attempted axis. The theorem
`observed_calls` links successful readings to the ordered row.
These facts do not verify the compiler's cast lowering,
allocation success, memory accesses, actual control flow, or origin
construction outside the modeled operations. The source function is
extensional and does not claim that host code reads unused entries.

## Counterexamples

With a padded span of 17 Å, the grid has nine cells per axis. Tick
18,000,009 is the first tick outside it. A failed second receptor discards
the partial table, whereas an invalid first query leaves the next valid
query free to return an empty success. At −2^-21 Å relative to origin,
the scaled word is negative and the shifted word positive. Using the
shifted word for the range test changes this branch. At 4294.96729475 Å
with zero origin, the scaled value is 4294967294.75. Adding half a tick
crosses the upper limit but still truncates to 4294967295. Both tests
on the host use the unshifted word. Masking out indices
0 and 1 must retain indices 2 and 3 at their original positions.
