# Final pose selection under a write quota

The question is which occurrences must be emitted from an already ranked
pool. A pose rejected as a near duplicate must neither consume a slot nor
block a later pose. For example, put one selected atom at 0, 0.75 and 1 Å
in rank order. At radius 1 Å with two slots, the result is **[0, 2]** in
zero-based input ordinals. The rejected middle pose is close to both
neighbors. The outside pair lies exactly at the radius and may coexist.
Truncating the pool before clustering gives **[0]**.

## Independent criterion

Assign one bit to every occurrence in the ordered list. A feasible mask has
exactly that length, at most the requested number of set bits and no
conflicting pair of set bits. Prefer a set bit at the first difference.
The answer is the unique lexicographically greatest feasible mask. This
criterion compares entire alternatives and has no evolving history.
Maximizing the number of outputs would give a different result. For atom
positions 0, −0.75 and 0.75 Å at the same radius and quota, priority keeps
only occurrence 0 although occurrences 1 and 2 could coexist.

[RetentionSelection.antt](../roundoff/src/RetentionSelection.antt) proves the
following statements.

* `Packed` checks every selected occurrence against all later selected
  occurrences. `Room` charges only set bits. `Avoid` allows an initial
  exclusion predicate for induction. It is empty in `select`.
* `sweep` extends the exclusion predicate only on acceptance. `best`
  proves optimality after `cap` for every quota, including zero.
  If the candidate is blocked, every feasible alternative skips it.
  Otherwise, with a free slot, every alternative skipping it loses at
  the first difference. A competing acceptance must satisfy both the
  previous exclusions and the newly added pairwise condition. At zero
  remaining slots, further exclusions cannot change feasibility.
  The argument needs neither transitivity nor symmetry.
* `unique` uses antisymmetry of mask priority. Distinct occurrences may
  carry equal keys. `prefix` proves that emitting the capped mask gives
  exactly the prefix of the accepted subsequence, in order. `first`
  covers the one-slot shortcut on nonempty input.
* `judge` uses [Greedy.stored_test and Greedy.decide_test](../roundoff/src/Greedy.antt)
  to decide the exact conflict relation, including the sign guard on the
  radius. `select` combines these decisions with optimality, uniqueness
  and the emitted-prefix identity. `contacts` and `refill` instantiate
  the one-atom example above with represented coordinates, a verified
  count and no premises. They force the bits [true, false, true].

For positive radius and a nonempty atom mask, conflict means the sum
of squared distances in the common frame is strictly less than the
represented radius squared times the atom count. The arithmetic target is
exact on the supplied binary64 inputs. For an empty mask the comparison
reduces to positive radius. Nonpositive radius disables all conflicts.
The guarded interface requires `Bounded r 8` and a supplied pairing for
each key pair satisfying `Fit`. A nonempty list needs good binary64
coordinates of magnitude at most 16384 Å, a represented count equal to
the list length from 1 through 8192, and a count below 2⁶⁴.
The empty list requires no count premise. A caller can supply arbitrary
pairs even for unused keys. Correct indexing into the same pose pool
with the intended mask is a caller obligation.

## Evidence and limits

[The differential](../tests/test_retention_selection.py) exercises 132
small synthetic cases in [rank_poses](../physics/src/pipeline.rs) and
[Cutoff::representatives](../physics/src/rmsd.rs). In a temporary copy,
the probe appends a caller to the private Rust module and uses the
development translation of Rattle kernels. It tags each row with its
ordinal in the unused ring field. An [independent oracle](../bench/retention_selection.py)
enumerates all masks in descending priority for up to eight rows. It
uses exact fractions for distances, and binary64 score addition followed
by stable sorting with negative zero first. Fixtures vary the quota,
priority order, signed zero, bias, radii, empty masks and external mode.
Two extra cases use a non-prefix index and a repeated index to distinguish
selection by prefix and accidental deduplication.
One four-atom case rounds the sum of squares to the threshold despite a
strict exact deficit. In a separate temporary copy, inserting
`output.truncate(limit);` immediately after sorting reproduces [0]
on the opening example.

The theorem starts after sorting and before the final clustering pass.
It does not verify the sort, the origin or precision of the ranking
scores, the earlier search shortlist, refinement, hydrogen placement,
Rust iteration, binding to the native executable, or the fallback
outside the guarded domain. External mode bypasses sorting and clustering
and is covered here only by a development differential. The upstream
caller separately checks the external count. These synthetic checks do
not establish pose quality or speed.

## Reproduction

With the pinned sibling toolchain, Python, pytest and a Rust 2024 compiler,
run from the repository root. The project audit includes
`RetentionSelection` through [Lib.antt](../roundoff/src/Lib.antt).

```sh
python3 -B -m pytest -q tests/test_retention_selection.py tests/test_proof_sites.py
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt report --no-cache src/RetentionSelection.antt)
```

The targeted file report checks 55 declarations and 206 dependency
modules with the project's trusted native `nat` extension. File-mode
diagnostics are in `declarations`. For the project audit use the
registered mutations in `scripts/proof_audit.py` and require a direct
rejection in the named declaration, with no unadmitted dependency.
