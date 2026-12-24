# Explicit hydrogen selection and attached writes

The four modules checked here concern the forward explicit donor of a
single external hit. The selected packet includes a hydrogen index and
its derivative vector. A zero angular partial suppresses the side write
without removing this index.

## Counterexamples

The first fifteen mutations at 1342fbb are described below. The current
nineteen checks in `scripts/proof_audit.py` name both module and declaration.
Three additional `RayAttachment.one` mutations omit the radial term
from the reference, exchange donor and acceptor targets, or use the
pre-angular sum as the final output. A fourth mutation in
`RayForward.resolve` substitutes the hydrogen field for the incoming
donor component. Rejection of an altered proof alone
does not establish the falsity of its new conclusion.

* **RayChoice.exact_order** checks the list [2, 2, 1]. Dropping the
  duplicate changes its length. Reversing it gives [1, 2, 2] and
  changes the first winner for a shared positive weight.
* **RayChoice.member** needs correspondence to the supplied list.
  A single candidate with weight 1 and ID 2 is maximal and beats the
  seed, but cannot belong to an unrelated empty list.
* **RayChoice.no_shortcut** needs a short ray. With H at the origin
  and D and A at opposite unit points, both lengths pass and the weight
  is 1. An unchecked shortcut would admit a zero packet here.
* **RayChoice.active** needs the shortcut weight to be zero. Use
  D = (2⁻²¹, 0, 0), H = 0 and A = (−3/4, 1, 0). The real cosine is
  −3/5, well inside the ramp, yet the donor ray is below the stored
  minimum length. Assigning that positive minimum as the weight makes
  this candidate beat the seed without satisfying the length premise
  of the required tangent calls.
* **RayScatter.scatter** has five controls. Set the field at indices
  0 and 2 to 4 and −0 respectively. At angular partial −0, skipping ID 2
  must preserve both entries. Clearing the field loses 4. Enabling the
  radial path adds +0 to −0, changing the base word. For angular partial
  1, first axis and derivative (2, −1, 0), the result at ID 2 must be 2.
  Updating ID 0 violates the frame, using the second axis gives −1,
  and validating a skipped receipt against zero permits an unchanged −0.

For the remaining controls use ligand donor 0, attached hydrogen 2,
D = (1, 0, 0), H = 0 and A = (−3/4, 1, 0) in Å. Use two radii of
1.75 Å, enabled angular scoring, a hydrogen bond coefficient of −1 and
all other interaction coefficients zero. Start the field at +0. The
surface gap is below −0.7 Å, so the bond switch is 1. The cosine is
−3/5. The pair energy is negative and its angular partial is −1.

* **RayAttachment.one** must return ID 2, distinct from the donor.
  It must use the hydrogen row. Moving H by t on x gives cosine
  $(-3/4-t)/\sqrt{(-3/4-t)^2+1}$, with derivative −64/125 at zero.
  The x update is therefore $-64/(125w)$ for stored width w = 0.76604444.
  Moving D along x leaves the cosine fixed. Substituting the donor
  target gives an error near 0.66837, above the attached update
  allowance of 0.000977 for these inputs.
* **RayForward.forward** needs the ordered roster. Replacing its
  equality by reflexivity permits an empty donor roster with a compared
  ID of 2. Reversing the role comparison permits a reverse winner of
  weight 1 when both roles are eligible. Its packet has no attachment
  although the proposed forward conclusion requires one. To test the
  positive-winner premise instead, set H = D and disable the reverse
  role. The sole short candidate ties the zero seed. The retained seed
  has no index and cannot equal any offered candidate.

## Scope and reproduction

The controls use the mathematical interfaces and selected arithmetic
of synthetic examples. They do not construct an entire native journal.
The proof assumes real call receipts, an ordered roster matching the
donor, and the recorded packet copy. The numerical conclusion further
requires the chosen hydrogen's coordinate, distance, ramp and incoming
field conditions. The full host loop and receptor topology remain
separate obligations.

With the pinned checker, run `antt report --no-cache src/NAME.antt`
from `roundoff` for each of RayChoice, RayScatter, RayAttachment and
RayForward. For each changed claim, copy the project to a sibling
directory and apply only the matching unique substitution. The
targeted checks on 1342fbb admitted 19, 5, 15 and 4 declarations
respectively. Each variant had one direct rejection with
`TypeMismatch` at the designated declaration. For the full integrated
audit run `bash scripts/ci.sh proofs` from the repository root.
