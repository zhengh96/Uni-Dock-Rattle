# Ordered Cartesian energy

Run `bash scripts/ci.sh proofs` for the full proof and mutation audit.

## Statement

`CartesianStitchObjective.objective` uses one job and dependent log.
The two contact phases share the same ligand sites and search weights.
The whole traversal starts from binary64 positive zero. For each enabled ligand index,
the postcondition of the wall addition takes the preceding state and
returns the exact initial word of the existing `CartesianRows.Logs`
entry. The next row reads the last accumulator of this journal, even
if the last pair was skipped. An empty row keeps the wall result.

The middle wall addition occurs only with an inner pocket and at least
one enabled site. Internal contacts follow their input list. The last
phase always adds the return of the full bias call, including +0 when
disabled. Alignment additionally adds the individual ring returns in
order. The strain addition occurs exactly when its weight compares
unequal to zero. These are the outer additions in
`Search::cartesian` in `physics/src/objective.rs`.

The result gives equality of the issued sequence and an independent
description using the search and internal tuples, equality of the last
observed state and the event terminal state, and bit-level equality to
the prescribed left fold. These constraints rule out replacing the
incoming state by an arbitrary word. The examples compare two empty
rows with zero walls. Replacing the second initial word by one or by
negative zero satisfies the old row validity predicate but violates
the new connection.

## Two closed rounding witnesses

`CartesianStitchExamples.rounded_job` and `swapped_job` instantiate
`objective` with a single enabled ligand site, a scan of an empty
receptor list, an empty internal list and two zero wall additions.
Both discharge `Valid`, including every addition postcondition, and
`Fits`. The alignment bias, one ring and enabled weighted strain give
the following synthetic input words after the walls.

| Job | Bias | Ring | Strain | After ring | Terminal binary64 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 1 | 2⁻⁵³ | −1 | 1 | +0 |
| Exchanged operands | 1 | −1 | 2⁻⁵³ | +0 | 2⁻⁵³ |

The first ring addition rounds a tie to even. The second job exchanges
the two complete operand records, retaining the prescribed call order.
This demonstrates order sensitivity with synthetic inputs. Neither job
claims that these operand values arise in a particular molecule.

The small word represents a target of 2⁻⁵³ + 2⁻⁴⁰ with cost 2⁻⁴⁰.
`missing_cost` proves that assigning zero local cost fails.
`python -m pytest -q tests/test_stitch_rounding.py` separately checks
the binary64 traces and computes the range and loss recurrences using
exact fractions. In both jobs the rounding allowance alone falls
below the actual final error. Including the operand cost covers it.
The audit mutates the non-pair event to omit its cost, requires the
exchanged terminal word to equal +0, and tests the zero-cost
counterexample after making the local input exact.

## Error and scope

For each actual operand x and current magnitude majorant m, assume
m + |x| ≤ 2¹⁰²⁰. Define l = 2⁻⁵³ (m + |x|) + 2⁻¹⁰⁷⁵. Advance m to
m + |x| + l. The final state deviation from the ordered real target
is at most the sum of l and the local absolute error cost at each
addition. Both recurrences start at zero. Skipped contacts incur no
cost. The pair costs are derived from `CartesianTraversal.Run` and are
2⁻³⁰ for external and 2⁻³³ for internal contacts, at the represented
surface and angular inputs on the existing domain.

Each non-pair operand supplies its word, real target and local bound
before the log. Its caller must establish `CartesianStitch.Accurate`
including finiteness and absolute error. This includes the entire
anchor subtotal and the weighted strain term. The disabled bias is
fixed to +0 with zero local cost. The proof does not derive the wall,
centroid, anchor, ring or torsion formulas or their local errors.
It assumes the source masks, grid, pair list, mode, ring sequence,
flags, positions and other inputs correspond to the host invocation.
The postconditions on each actual addition and contact are hypotheses.
The log's last word denotes the returned energy in the model. Binding
an executable and its return value to these data, and bounding the
whole gradient, remain separate obligations.
