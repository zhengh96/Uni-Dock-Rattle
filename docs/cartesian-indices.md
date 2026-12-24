# Intermolecular candidate enumeration

The reference in `CartesianRows.reference` enumerates the Cartesian product
of the original active ligand and receptor indices in row-major order.
It reads both arrays directly and retains the pairs whose exact squared
distance between binary64 coordinates is strictly below 64 Å².

## Entry points and evidence

Run the following from the project root with the pinned toolchain.

```sh
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt check --no-cache src/CartesianRows.antt)
python -m scripts.proof_audit
```

The audit includes fourteen direct rejection checks for changes to indices,
row order, multiplicity, cutoff or pruning premises.

* `index_sound`, `index_complete` and `indices_distinct` link a mask to
  enabled original positions. `product_sound`, `product_complete` and
  `product_distinct` prove coverage and uniqueness within and across rows.
* `prepare` constructs the intermolecular inputs at the two indices.
  `batch` either includes the candidate or skips it. The full scan uses
  `scan_safe`. For a skip, `Safe` requires coordinate bounds and three
  nonnegative lower bounds on the absolute component separations whose
  squared sum reaches 64. `omitted` proves exclusion from these inequalities.
  An extra visit to a far pair is permitted.
* `Logs` contains an incoming energy and a dependent journal per enabled
  ligand position. `Valid` requires exclusion certificates and the existing
  `CartesianTraversal.Run` contract for each generated row. In `tagged`,
  `strict_decision` connects the actual case of each observation to the
  exact cutoff. `batch_correct` then proves a row's observed index order.
* `coverage m g ls rs logs ok` yields equality of the observed key sequence
  with the independent reference, uniqueness and both directions of
  membership. For any two valid strategies on the same inputs, composing
  the first equality with the inverse of the second gives the identical
  sequence of calls. The result includes empty rows and coincident points.
  Entries outside `ls` and `rs` cannot occur. Distinct indices at the same
  coordinates remain distinct entries.

## Scope at the host boundary

The ligand mask is intended to encode `kind != 0` in
`physics/src/objective.rs`. The receptor mask additionally requires
`pocket.contains_receptor` as in `physics/src/input.rs`. A caller must connect
both masks and array accessors to the actual original positions and lengths.
The receptor grid builder iterates over the heavy list in order and appends
to each selected cell. Its fallback returns the heavy list. The model
represents an order-preserving choice per pair. A host proof still needs
to show that `Grid::build` and `lookup` return exactly that subsequence,
that each omitted key has the lower bounds, and that native indices cannot
overflow or alias. Numeric inputs, flags and direction come from the model.
Their construction by the host requires a separate binding.

The theorem concerns the intermolecular calls in `Search::cartesian`.
Use each row's `Run` with `CartesianTraversal.traversal` for its energy,
subject to the existing state and magnitude hypotheses. Establishing how
wall energy updates link these incoming states, enumerating internal pairs,
and proving gradient writes require further results.

## Concrete negative cases

* A false receptor mask can hide a coincident pair. An implementation
  appending an index twice cannot be represented by a single choice per
  pair. Both illustrate why the host-list equality is still required.

* Masks `[false,true,true]` and `[true,false,true]` yield
  `[(1,0),(1,2),(2,0),(2,2)]` before the cutoff. Renumbering surviving
  sites, reversing rows or duplicating the last entry changes that sequence.
* For a single enabled pair separated by (127/16, 0, 0) Å, the exact square
  is 16129/256 Å². A threshold of 63 would allow dropping this active pair.
  At (8, 0, 0) Å the exact square is 64 and exclusion is valid.
* Two coincident sites at (0, 8, 0) Å have zero separation. Subtracting
  the receptor z coordinate from ligand y would manufacture an 8 Å lower
  bound and allow an unsound skip.
