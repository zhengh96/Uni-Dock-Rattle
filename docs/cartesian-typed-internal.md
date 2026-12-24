# Intraligand flags in the Cartesian journal

[`CartesianTypedInternal`](../roundoff/src/CartesianTypedInternal.antt)
connects [the original ligand indices](cartesian-journal.md) to the
[joined energy log](cartesian-stitch.md). Each ligand entry combines
its geometric site with four Boolean marks.

* `prepared_flags` takes the generated `contact_flags` postconditions for
  the ordered sites. It proves both directions of the eligibility predicates
  for the fields of `CartesianInternalJournal.prepare` and equality to
  the flags calculated with the **marks** exchanged. The coordinates,
  radii and ordered indices stay in their original positions.
* `typed_run` uses the original `Traversal.Run`. For each hit, the same
  displacement, surface and full internal gradient results satisfy the
  generated contracts at those sites with the exchanged flag calculation.
  It keeps the original energy addition. A miss carries the incoming word
  unchanged and needs no flag call. The tagged visits match the keys
  extracted from the recorded internal return tuples, in order.
* `typed_objective` takes one valid job log. It preserves the external
  row order, starts the internal traversal after the optional inner wall,
  derives the tagged sequence for the strict reference visits, and retains
  the same ordered objective additions and output word.

For each hit the host supplies the correspondence of both geometric sites
to the marked ligand and the classifier postconditions on its returned
bits. It must bind those observations to live arrays and calls. The proof
preserves supplied pair multiplicity, including duplicates. Atom typing and
topological exclusions require separate evidence. The [external proof](cartesian-typed-external.md)
covers the receptor classifier under its own hit premises. The Boolean step is exact. The existing numerical premises and
error allowances remain unchanged. CPU time share is unmeasured.

## Distinguishing inputs

The [synthetic test](../tests/test_cartesian_typed_internal.py) puts a
donor at x = 0 Å and two acceptors at −2 and 8 Å. All other coordinates
are zero. Keep the external box wide, with no receptor sites. The centroid
at 2 Å and the inner upper face at 1 Å give a wall increment of 10.
Set internal scale to one, hydrogen bond weight to −1 and other pair
weights to zero. The ordered input (0,1), (0,2), (1,0), (0,1) produces
the accumulator sequence 10, 9, 9, 8, 7. The second candidate lies at
the strict cutoff. This is an independent arithmetic example for an
already supplied pair list.

| False change | Contradiction |
| --- | --- |
| Read the left marks twice | The donor alone cannot accept. |
| Read the receptor flag table | Its unused entries may all be false. |
| Use the first radius twice | 1.8 + 1.8 differs from 1.8 + 1.7 Å. |
| Use aromatic eligibility for bonding | With no aromatic marks the first term changes from −1 to 0. |
| Start the tail at the preceding input word | The skipped second candidate must keep 9, not 10. |
| Repeat the left index in a visit | The first key changes from (0,1) to (0,0). |
| Seed internal contacts before the inner wall | The first addition would produce −1 instead of 9. |

The uncached single-file check at `f971c84` admitted 15 declarations
and checked 283 imported modules. The native natural-number extension
remains trusted. Each targeted mutation produced a direct `TypeMismatch`.
The selected Python tests passed 92 cases. The full proof suite and
native build were outside this check.

```sh
python3 -m scripts.gradient_binding --check
python3 -m pytest -q tests/test_cartesian_typed_internal.py tests/test_proof_sites.py tests/test_gradient_binding.py
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CartesianTypedInternal.antt)
```

To challenge the statement, apply each matching replacement from
[`MUTATIONS`](../scripts/proof_audit.py) in a fresh copy and repeat the
single-file report. Check the named declaration's first error and
require an empty `depends_on_unadmitted` list.
