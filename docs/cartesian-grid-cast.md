# From binary64 pocket coordinates to an ordered row

## Scientific contract

For an attempted axis let fl denote one round-to-nearest, ties-to-even
binary64 operation. Coordinates and the stored origin are finite with
absolute value at most 16,384 Å. Compute

```
u = fl(fl(a − origin) × 1,000,000)
z = fl(u + 0.5)
```

The guard applies to u, inclusively from 0 through 2³² − 1. The index
uses the Rattle saturating unsigned conversion of z. The proof of
`CartesianGridCast.interval` uses monotone rounding and representable
end sums. A successful guard implies 0 ≤ z ≤ 2³² − ½. Thus the result
x satisfies x ≤ z < x + 1. This statement is exact for the rounded
word. The earlier grid omission theorem separately bounds errors from
real coordinates to lattice distances. Closing the upper inequality
would admit the preceding integer at a cell boundary. Saturation at
2³² illustrates why the range premise matters.

## Which statements compose

1. The verified Rattle functions `shifted_tick` and `grid_index` return
   the two floats and the guard with its u32 result. The host calls
   both in `physics/src/grid.rs`. The contract extractor emits both
   predicates in `GradientNative.antt`. `CartesianGridCast.from_source`
   consumes them and derives the exact branch and index.
2. `CartesianGridConcrete.reading` starts with a lookup availability
   bit. A missing position requires no calls. Each subsequent call is
   required only after the previous guard passes. An unavailable or
   rejected point gives the missing reading. Three successes give the
   ordered x, y, z ticks.
3. `routed` and `masked` specialize the [routing model](cartesian-route.md)
   to the concrete cast. An alternate entry, `observed_calls`, accepts
   returned readings and derives the conditions for [grid safety](cartesian-grid.md).
   For that source and mask the bucket has distinct indices. Failure
   returns the full roster with a false flag. Every matching traversal
   journal satisfying `CartesianTraversal.Run` has exactly the ordered
   keys of the strict squared-distance reference on that masked row.
   The statement quantifies over such journals. It does not construct a
   journal from host execution.

The second entry permits an arbitrary source with evidence required only
on success. For example, a missing endpoint forces fallback even when a
real pocket would build a table. A caller-supplied false membership bit
can remove a receptor from both the candidate and reference rosters.
The host still has to supply the actual pocket, mask, geometry, arrays
and their lengths, and connect actual reads, pushes, row returns and
journal entries to this model. Allocation, compiler lowering, the
floating-point environment and the AnTT native extension for naturals
remain trusted. The result covers one intermolecular row. Intramolecular
exclusions, full objective gradients, search and ranking need other proofs.

## Reproduction and counterexamples

Use the pinned Linux toolchain in `versions.env`. Run each gate in a
fresh working directory with the prerequisites in [the build guide](../README.md).

```sh
python3 -m scripts.gradient_binding --check
bash scripts/ci.sh development
bash scripts/ci.sh proofs
bash scripts/ci.sh rattle
```

* UDR-GRID-001. With a pocket [8,9]³, the stored origin is zero.
  Use x = 2 + 2⁻²⁰ for the query and x = 10 + 2⁻¹⁷ for the receptor.
  Both y and z are 8. The receptor is in cell 5. Truncating u instead
  of z moves the query from cell 1 to 0. The development regression
  `grid_candidate_changes_before_the_strict_cutoff` then reports an
  empty list in place of [0]. Both distances exceed the cutoff, so a
  final energy comparison misses this defect. With query x exactly 2
  the correct grid also returns a successful empty list.
* At 10 Å versus 2 Å and its adjacent binary64 values, the computed
  squared distance is 64 for all three. Only the receptor immediately
  above 2 is inside. See `grid_cutoff_ties_across_four_cells`.
* The native negative controls change the guard operand and the cast
  operand separately. Six additional AnTT variants cover skipping the
  last guard, exchanging two axes, ignoring availability, substituting
  placeholder ticks, reversing the fallback flag and offsetting mask
  indices. Direct rejection measures proof sensitivity. Numerical
  witnesses and independent statement checks are separate evidence.

## Evidence limits

In the targeted Linux check of d7aa7e1 the new module had 15 admitted
declarations and no holes. The six variants each failed at the intended
declaration. The five grid tests used the development dialect. The
earlier native program built from the matching arithmetic source ran
three previously exposed Astex requests (1G9V, 1S19, 2BSM), reproducing
the earlier numeric responses byte for byte. This reused library
artifacts. It supplies no timing comparison or transferable CPU sample
credit. The first cold combination 5d49414 failed eight tests because
the pair extractor rejected the new import. Commit 7b2cd01 fixed its
strict list and refreshed both checked input digests.

Controlled records include UDR-20261220-CAST-001
(`e0907a7dece8916274e520427ae993323bd42df152d1c93b82224500786466f7`)
and UDR-20261220-RE001-01
(`e38cda18d25b2952f9947e3f645c0390e9a3be2eddf604feca7127222027c853`).
These are manifest hashes. The archives include logs of failed checks
and the candidate-level regression. The first lists skipped symbolic
links separately. Restricted inputs and raw reports stay outside Git.
