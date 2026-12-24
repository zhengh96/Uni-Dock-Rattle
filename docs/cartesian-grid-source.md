# Which grid calls determine one Cartesian row?

The [call theorem](cartesian-grid-cast.md) permits a supplied source to
report an absent endpoint. In an actual pocket a successful empty bucket
can contribute the same active keys as a fallback scan. Comparing only
those keys will miss a changed branch, a performance change or an
omitted candidate outside the cutoff.

## Model and result

`CartesianGridSource.actual` takes the pocket, length of the receptor
coordinate array and the pairs of values returned at each attempted
axis. It computes the origin from the padded pocket, checks each
receptor index against the array length and constructs optional ticks
from the actual guard and index fields. The independent reference
`CartesianGridRead.source` uses the input binary64 words and the
mathematical conversion throughout.

`Checked` requires both extracted kernel contracts on the padded high
endpoint, then on each reached receptor in order, then on the query only
after a successful build. No information from a skipped point or a
skipped axis is required. The size limits apply to the whole roster.
A failure after earlier bucket writes invalidates the entire table.

* `inspected`, `built` and `found` prove equality of the guard results.
* `reached` recovers call evidence for every retained ID when construction
  succeeds. `same_bucket` needs point agreement only on those IDs.
* `same_row` identifies the complete ordered bucket and success flag with
  the independent coordinate model, including repeated source indices.
* `contacts` specializes to a one-pass mask. Its distinctness result
  applies to this roster. For every matching traversal journal satisfying
  `Run`, the observed active keys are the original masked indices
  selected by the strict distance test, in order.

These are conditional proofs for a model of the host loops. Every reached
axis, including an endpoint that fails a guard, must have coordinate and
origin magnitudes at most 16,384 Å. The finite, ordered input box
[20000,20001]³ can build a table outside this domain. Each ID must denote
the same point throughout the row. `same_row` allows a roster containing
an out-of-range index and proves the fallback choice. It does not justify
indexing that roster downstream. With zero coordinates and roster [0],
the fallback still contains 0. The host must supply a well-sized roster,
correct mask, matching model and arrays, correct loop execution, and
a traversal journal. Memory safety, origin arithmetic in compiled host
code and compiler correspondence are separate obligations.

## Checks

Run `bash scripts/ci.sh proofs` and `bash scripts/ci.sh development`
on Linux with the pinned toolchain. At eddc09d AnTT checked 25 declarations
without holes. Six directed changes were rejected at the intended
declarations. They exchange the pocket endpoint, ignore array length,
force a zero-length reference, force the success flag, empty the
reference roster or use receptor coordinates for the ligand.

The regression `grid_row_distinguishes_missing_endpoint_from_successful_empty_bucket`
checks a successful empty list, a failed query followed by a valid query,
a missing grid, an invalid first or second ID and a single overflowing
endpoint. Only x is widened. If the overflow check is removed the
saturated shape still passes the volume limit. We observed the faulty
fallback, saturated endpoint and partial-table variants fail their
specific assertions. The 73 development tests passed on the unchanged
implementation. These checks do not attribute CPU time to the new proof.
