# One rotor in internal-pair enumeration

Verified CPU time is unmeasured. The change covers the decision for one
torsion in [internal_pairs](../physics/src/topology.rs#L215). The host
still validates the input, builds the state tables, visits pairs, filters
them by atom kind and exclusion rules, and stops at the first separating
rotor. This step uses no coordinates or floating-point comparisons.

For a given pair of indices and one torsion, the independent criterion is
that neither index is one of its two central atoms and exactly one index
belongs to its mobile list. A third atom collinear with the central atoms
still counts as off-axis in this topological test. Passing the filter does
not guarantee a change in distance under rotation.

## Representation

Each row starts with zeros. Mobile writes of 1 precede the two central
overwrites of −1. A central atom may therefore belong to the input mobile
list. The call encodes each **final** label as two bits.

| Label | Free from this axis | Mobile after overwrites |
| --- | --- | --- |
| −1 | false | false |
| 0 | true | false |
| 1 | true | true |

[rotor_split](../physics/src/lib.rt#L934) takes left and right free flags,
then left and right mobile flags. Its [contract](../physics/specs/Lib.antt#L113)
rejects an axis endpoint regardless of either mobile flag. For two free
sites the labels are bits, so unequal labels mean exactly one mobile site.
This also explains why an axis overwrite cannot destroy a valid separation
on that row. Other rows have independent axes.

The old predicate could skip the second state read for a left axis.
Both reads are now eager within the same row. Both indices are loop
indices below the common allocated length. The lookups have no side
effects. The order of rows and all invalid-input checks are unchanged.
In particular, even a later malformed torsion aborts preparation before
the first predicate call.

## Reproduction and controls

Run these checks from the project root on the pinned development host.

```sh
python3 -B -m pytest -p no:cacheprovider -q tests/test_intra_native.py tests/test_dev_dialect.py
(cd physics && "$ANTT" check -j 1 --no-cache specs/Lib.antt)
```

[The test](../tests/test_intra_native.py) renames only the rendered
predicate in a temporary Rust program. Its wrapper logs the four input
flags and the return bit. The independent checks use all 16 Boolean
assignments, then a seven-site example exercising all nine reachable
state pairs in 25 ordered calls. The latter includes a masked site, a
reversed exclusion, overlapping mobile sets and a separate row with both
an invalid dihedral and a duplicate mobile write. The test compares the
entire trace and ordered pair output.

At `1f3f4f0d`, all six isolated changes below failed the test. Apply one
change per fresh copy, including a local copy of the test so that its
resolved path names the changed checkout.

| Change | First discrepancy, zero-based |
| --- | --- |
| Replace the free conjunction by the right flag | truth row 5 |
| Replace it by the left flag | truth row 9 |
| Remove the negation of the right mobile flag | truth row 14 |
| Pass the left mobile flag twice | call 1 |
| Restore the old host comparison in place of the call | 25 missing calls |
| Reverse the rotor iterator | call 0 |

The unmodified development renderer also passed the separate five-site
set comparison from `d85f2d32` on 1,664 inputs, before and after the change.
For that check, export its `tests/test_intra_rotor.py` and
`roundoff/src/IntraRotor.antt` together into an isolated copy if absent.

The standalone specification admitted 110 declarations with no rejection
or holes. A temporary copy imported `refl` from `std.Path` and appended a
reflexivity proof for each literal input tuple in lexicographic order
(false first), with the expected bit from the test. All 16 passed.
Replacing `(lf && rf)` by `rf` or `(not rm)` by `rm` in that specification
caused direct `TypeMismatch` errors at rows 5 and 14 respectively.
These checks cover the specification and the Rust preview. The Rattle
compiler verdict, generated contract bridge and fidelity of the host
transcript require separate verification. Historical measurement scripts
that pin both source files require an explicit review of the new hashes.
