# Intraligand exclusion rows

UDR-INTRASET01, exclusion component. The implementation under study is
[internal_pairs](../physics/src/topology.rs#L216) at `faa371a7`. The proof
covers the Boolean exclusion test before the separate torsion condition.
It uses no floating-point operations or physical distance thresholds.

## Meaning of a row

For a directed adjacency list `nb`, start at site i. If the original
exclusion list is empty, mark site j exactly when there is a walk of
length 1, 2 or 3 from i to j. This permits revisiting sites and passing
through kind-zero sites. An isolated site does not mark itself. With
a nonempty exclusion list, mark j exactly when either (i, j) or (j, i)
occurs in that list. This switch is global. An empty row in the
explicit table then marks nothing, even for adjacent sites.

Three small distinctions matter.

* On a chain 0–1–2–3–4, row 0 marks 3 and leaves 4 clear under the
  walk rule. The sole explicit pair (4, 0) reverses both answers.
  Row 1 then marks nothing.
* With only edge (0, 2), row 0 marks 2. Row 1 must leave 2 clear
  regardless of the prior state. Retaining a stale bit loses a
  candidate before the torsion test.
* A self-pair pushes twice. The rows for (1, 1), (2, 1), (1, 2)
  give the ordered writes [1, 1, 2, 2] at 1. The final Boolean mask
  cannot distinguish this from writing [1, 2].

## Checked statement

[IntraExclude](../roundoff/src/IntraExclude.antt) models one projected
row of the two unconditional pushes per explicit pair. In walk mode
`visit` emits each first neighbor, then each of its neighbors followed
by that neighbor's adjacency list. `marked` folds this ordered list
from an arbitrary old bit. Its final value is true iff the bit was
already true or its index occurred. The `three` and `both` proofs
recover the walk witnesses and the original pair-list membership,
respectively, in both directions.

`skipped nb xs i j` starts that fold from false. `correct` connects
true to `Excluded nb xs i j` and back. `kept` connects false to the
negation of the same predicate and back. These two theorems are over
total adjacency functions and all natural indices.

`reset` connects this calculation to a finite fill at any j below n,
for every previous mask. No reset is required of a kind-zero row
which the host skips without reading its mask. `active` additionally
derives that each emitted target is below n, and relates the processed
mask to the predicate at every valid query. Its `Legal` premises concern
only the original references. Every neighbor of an in-range site and
both endpoints of every explicit pair must be in range. The latter
condition also makes the two explicit table destinations valid.
Requiring valid adjacency even in explicit mode is sufficient and
stronger than necessary for that branch.

Host correspondence still requires that the finite ligand and
adjacency arrays have the same length, that references and the
global emptiness test are faithful, and that the stated fill and
loop semantics hold. This file does not prove the parser, validation
errors, allocation, compiler, active-site or torsion filters, ordered
pair enumeration or subsequent use by the energy/gradient loop.

## Independent checks and reproduction

[The tests](../tests/test_intra_exclude.py) extract the unchanged
`internal_pairs` function and compile it with Rust using minimal record
types for the fields read. Five live sites each get a singleton mobile
set and two additional kind-zero sites serve as axis endpoints. This
makes every live pair pass the torsion predicate. The Python oracle
computes three successive set frontiers independently of the nested
loops. It compares the complete ordered list of retained pairs for
all 1,024 undirected simple graphs on five labelled vertices under
three exclusion lists. A final directed multigraph traverses both
kind-zero sites. All 3,073 outputs matched.

In separate copies of that function, five one-at-a-time changes were
detected. Graph numbers encode the lexicographic upper triangle with
(0, 1) in the low bit.

| Change | First failure |
| --- | --- |
| Omit the fill | Graph 0, explicit (4, 0) |
| Omit the third hop | Graph 21, empty list |
| Omit the reverse push | Graph 0, explicit (4, 0) |
| Select the walk branch when the local row is empty | Graph 3, explicit (4, 0) |
| Skip first neighbors of kind zero | Directed multigraph |

The first Linux run passed three controls and failed on the missing
proof interface. After including the archived fixture used by the
private skill-integrity tests, the original combined focused suite,
which also included those tests, passed 30 tests.
The skill checks and command below use the pinned environment with
`ANTT` set to an absolute executable path. Register `pub mod IntraExclude`
after `CartesianIndices` in the isolated library and include the eight
associated mutations in the audit list.

```sh
python3 -B -m scripts.research skills
python3 -B -m pytest -q tests/test_intra_exclude.py tests/test_proof_sites.py \
    tests/test_proof_diagnostics.py tests/test_skill_discovery.py
(cd roundoff && "$ANTT" report --no-cache --no-advice src/IntraExclude.antt)
```

The file-level report admitted 28 declarations, checked 37 imports,
used only the `nat` native extension and recorded no holes or assumptions.
For each intervention copy `roundoff` to a clean sibling, apply its
unique replacement and repeat the same report there. The reset,
depth, reverse push, mode, stale accumulator, initial bit, bound and
duplicate-store controls each produced a direct `TypeMismatch` on
the designated declaration. The nine reports together took about
19.5 child CPU seconds and 21 wall seconds on one Linux thread.
The proof and synthetic host comparisons are separate evidence.
This task did not run native Rattle, the full proof gate or profiling.

* Proof SHA-256 `dfc2b961d442f869ad8b7081f48ec996aa7f9f98b9cb5421ac1bc62a8f28015a`
* Topology SHA-256 `2646cfa60a02929e86f69fbed1632c99c99c9601419b617a18229737bfd3eedd`
* AnTT SHA-256 `43bf1d3fc26fe31fbde7403ed3814701e000e6c7106904b9109a95f0a026634c`
