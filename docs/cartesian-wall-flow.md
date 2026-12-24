# Wall energy and gradient through the external search rows

The covered loop in [objective.rs](../physics/src/objective.rs) starts
from positive zero and a cleared gradient. For each heavy ligand site it
adds one wall energy, processes the selected receptor contacts, then
adds the local gradient to that site's current value. An empty receptor
row still performs both wall operations.

## Mathematical scope

For one stored point and stored pocket faces in Å the reference is

$$
W(x)=10\sum_{a=1}^{3}\max(\ell_a-x_a, x_a-h_a, 0).
$$

All nine values must be canonical finite binary64 numbers of absolute
value at most 16,384, with $\ell_a\le h_a$. The generated
[`box_wall` contract](../roundoff/src/GradientNative.antt) fixes the
evaluation order. [CartesianWallBox](../roundoff/src/CartesianWallBox.antt)
derives finiteness and an absolute error of at most $2^{-31}$ per box.
The components support $W$ at the stored point and select positive zero
on the faces. The subgradient concerns the real reference. A rounded
energy is locally constant at many points.

The local error allowance is $2^{-38}+2^{-37}$ for each subtraction
and running addition together, including subnormals. Scaling once adds at
most $2^{-34}$, giving $106\cdot 2^{-38}<2^{-31}$ overall. The accuracy
claim uses slope 10. The score pass at slope $10^6$ is outside this proof.

## One receipt per row

[`CartesianWallJoint.joint_rows`](../roundoff/src/CartesianWallJoint.antt)
uses one function `out` of ligand index and one dependent row log `logs`.
`out i` contains the energy and three components of the same wall call.

* `CartesianWallRows.Calls` requires the site and face domain, the native
  box postconditions and the actual wall addition for every selected
  ligand. The next row uses the previous row's last journal state.
* `CartesianRows.Valid` supplies geometric pruning evidence, contact
  contracts and the observed accumulator transitions for those rows.
  `CartesianJoint.Ready` supplies local update bounds and receipts
  including the recorded attachment decisions.
* The conclusion links the ordered energy events and final word,
  derives the wall subgradients, and fixes the wall vector and contact
  order in each gradient block. The per-axis projection includes earlier
  attached-site updates. The same ordered contact results supply the
  observed search tuples and their energies.
* With `CartesianEnergy.Fits` the returned subtotal equals the sequential
  binary64 fold and satisfies the [energy error recurrence](cartesian-stitch.md).
  This premise bounds the accumulated magnitude using input words.

The result ends before the centroid term. `CartesianWallRows.inner_call`
separately discharges the optional energy step for a supplied represented
centroid. Computing the centroid, sharing its gradient, remaining objective
phases, overall gradient accuracy, and relating the modeled masks, calls
and logs to live host arrays remain outside this result. No new CPU time
attribution is claimed.

## Falsification and replay

The [checked witnesses](../roundoff/src/CartesianWallJointExamples.antt)
use an empty receptor list with a site at $(2,0,0)$ and box $[-1,1]^3$.
The energy and x component are both 10. A zero vector also passes the
local update preconditions on an empty row, but writes zero and fails
the shared layout. On a lower face the required component is positive
zero, so returning $-10$ violates the separate endpoint witness.

With each coordinate 16,384, each lower face −16,384 and each upper
face $-16384+2^{-39}$, every distance rounds up to 32,768. The returned
energy is 983,040 and the exact error is $30\cdot 2^{-39}>2^{-35}$.
This refutes the tighter bound even with strictly ordered faces.

Run from the project root on Linux with the pinned toolchain.

```sh
python3 -m scripts.gradient_binding --check
python3 -m pytest -q tests/test_cartesian_energy.py tests/test_gradient_binding.py tests/test_proof_sites.py
cd roundoff
../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CartesianWallJointExamples.antt
../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CartesianWallExamples.antt
```

For the full proof and mutation gate run `bash scripts/ci.sh proofs`
from the project root. Native compilation and implementation rejection
use the separate `bash scripts/ci.sh rattle` gate.
