# From a donor choice to the Cartesian gradient

The [decision](../physics/src/score.rs) depends on the **represented**
direction weights. A nonrotatable donor without hydrogens returns one
and has no attachment. A nonempty list starts from zero, updates only
on a strict increase and retains the first maximum, including its three
derivative vectors and hydrogen index. The [fold proof](direction-fold.md)
covers repeated indices. If every weight is zero the seed survives.

## Which derivative is used?

[DirectionRoles](../roundoff/src/DirectionRoles.antt) takes an ordered
ligand and receptor pair. The ligand donor requires the opposite site
to accept. Otherwise its incumbent has weight zero. The reverse call
requires the opposite roles and an incumbent strictly below one. Its
replacement predicate compares finite weights without a tolerance.

* When the reverse role is ineligible or fails to improve, retain the
  ligand donor derivative and the attached derivative at the selected
  index, if present.
* A strict reverse winner supplies the acceptor derivative at the moving
  ligand site. It has no moving attachment.
* Skipping an eligible reverse call needs an upper bound. A tolerance
  of 2⁻⁴² near one admits the next larger binary64 number, which would
  beat a saturated incumbent. [DirectionBound](direction-bound.md)
  derives the exact upper bound from the native explicit response and
  monotone rounding. For a skipped role this is a statement about every
  consistent counterfactual candidate fold. No reverse execution is inferred.

## Same hit and write suffix

A retained payload alone proves neither a call nor a store. In
[DirectionHit.same_hit](../roundoff/src/DirectionHit.antt), the first
entry of a suffix of the [gate journal](cartesian-angle-gate.md) must be
an external hit with an evaluated reply. The theorem recovers dispatch
for the same typed sites and returned lengths. It ties the actual
search-gradient contract to the weight, local derivative and attachment
in that hit. Independently supplied Boolean flags cannot replace dispatch.

For each axis, the conclusion identifies the local accumulator after
processing the suffix and the field after all optional attachment
updates. Their first contributions use the selected payload. The rest
come from the later hits in journal order. An attachment with a nonzero
angular partial must have a native update receipt using the current
field value. The same index with a skipped tag cannot satisfy
`SideCheck`. A zero partial produces no write. This distinction matters
even if adding a small term would round back to the old value.

The host still supplies the gate records, the candidate list and order,
the correspondence to actual rays, the copy from the chosen record and
the native updates with their domains. Use a suffix at the correct
incoming accumulators. Array identity, the error of the ray derivatives,
the rotatable cone bound and the ordering of unrounded responses remain
open. At ties the proof specifies an executed branch without asserting
a unique mathematical derivative.

## Checks

Run the following with the pinned toolchain.

```sh
python3 -B -m scripts.gradient_binding --check
python3 -B -m pytest -q tests/test_direction_{roles,fold,bound,hit,witness}.py
bash scripts/ci.sh proofs
bash scripts/ci.sh rattle
```

The two full gates above are reproduction instructions. The development
record below covers specific checks only.

* At `9e9395d` the uncached roundoff project admitted 2,023 declarations.
  Across the successive fold, role, write and range stages all 23
  altered statements failed directly by type mismatch. The integrated
  subset ran 50 Python tests with two skips.
* At `6ab88b3` the pinned Rattle binary rechecked the project against a
  previously built library and action graph. The production ELF SHA-256
  was `362a7e857b376a54885f5ad0e38498aae0373e7ac391c355466dbf8fb6019bc9`.
  Three Astex replies matched the recorded `a9aa303` responses byte for
  byte at seed 1234567. Four altered Rattle predicates passed contract
  generation but failed theorem checking.
* The rebuilt enumeration probe SHA-256 was
  `1072746a97f52f263354d5445447c8542b2f6ca5dc82436c45acf6deb0cb0a8e`.
  The [eight branch witnesses](direction-witness.md) and seven paired
  angle toggles checked 68 and 49 fields. Separate the probe from the
  production ELF. Neither the responses nor the unchanged executable
  digest identify the selected instruction addresses.

The controlled manifest digests for UDR-20261220-CHOICE01 and
UDR-20261220-CHOICE02 are respectively
`32e64c5d94347175fc5c43218b173be45a370713f748bb218244fea696447d6b` and
`bfc30179b8128a35ffd0697389e756592262df17321bcc22c5bfa6ae3356d4a9`.
Verified CPU time share is unmeasured on this revision. These runs
do not measure speed, population quality or full-engine correctness.
