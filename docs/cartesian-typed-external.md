# External contacts in the Cartesian journal

[CartesianOuter.external](../roundoff/src/CartesianOuter.antt) takes a single
indexed journal for the ligand rows. It now returns two more facts about
that same journal.

* [Checked](../roundoff/src/CartesianTypedExternal.antt) ties the marked sites,
  displacement, contact surface, complete search-gradient return and scalar
  addition together at each hit. The proof uses the ligand index on the
  left and the receptor index on the right. A miss preserves the incoming
  accumulator without requiring a classifier call.
* The observed ordered list of pair keys and flag triples equals the list
  from the reference scan with the two sets of marks exchanged. The
  comparison exchanges only the Boolean inputs. It keeps positions, radii,
  charges, charged scaling and gradient orientation in their original order.

The proof transports the existing generated contracts over equal sites
and over the classifier equality. It preserves coverage, row order, wall
and energy linkage, gradient layout and the previous conditional error
bound. The aromatic coefficient in this search model is zero. The Boolean
substitution introduces no numerical error.

## What the caller still supplies

For each hit, `Calls` requires both geometric sites to correspond to the
marked arrays and requires the returned flag triple to satisfy the native
contract. `Runs` supplies the arithmetic receipts. The direction value is
still supplied. Live array identity, atom typing, angle selection and
attachment derivatives remain open. The diagnostic observer on 66f4645
recorded row identities and contacts. It did not capture every arithmetic
operand. Verified CPU share for this change is unmeasured.

## Distinguishing cases

Use an inactive ligand at index 0 and an active donor at index 1 at x = 0.
Place receptor acceptors at x = 2, 3 and 8 Å and an inert site at x = −2 Å,
in index order 2, −2, 3, 8. All other coordinates vanish. The first
three sites are visited in order. The final site misses the open cutoff.
Set the donor radius to 1.8 Å, the acceptor radius to 1.7 Å and all
aromatic marks to false. With a unit direction, bond weight −1, other
pair weights zero and incoming energy zero, the first addition gives −1.
The neutral second contact must preserve −1.

| Mutation | Distinguishing observation |
| --- | --- |
| Read receptor marks at the ligand index | Receptor 1 is inert at the first hit |
| Read ligand marks instead of receptor marks | Ligand 0 is unmarked at the first hit |
| Repeat the ligand radius | The first radius sum changes from 3.5 to 3.6 Å |
| Use the aromatic flag for bonding | The first saturated term disappears |
| Reset the tail accumulator | The inert site would retain zero |
| Drop the first row's tagged visits | The three ordered contacts disappear |

At `bd26072` the focused Linux checks passed 124 tests. The uncached
checker accepted both modules. Six new controls and eight existing outer
controls failed directly with `TypeMismatch` at their named declarations.
An earlier attempted mutation gave only `BoundaryMismatch` and was excluded
from the semantic evidence. The final concatenation proof uses two
explicit path applications to give a direct type diagnostic.

```sh
python3 -m pytest -q tests/test_cartesian_typed_external.py tests/test_proof_sites.py
(cd roundoff && "$ANTT" report --no-cache src/CartesianOuter.antt)
```

The [audit](../scripts/proof_audit.py) applies each replacement in an
isolated copy. The [internal counterpart](cartesian-typed-internal.md)
uses two ligand sites and preserves the supplied exclusion list.
