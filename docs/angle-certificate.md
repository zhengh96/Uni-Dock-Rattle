# Two off-cut dihedrals with identical rounded projections

The two represented structures below approach opposite sides of the
negative x-axis of `atan2(y, x)`. The ordered binary64 operations supply
exactly the same input on both sides, including the sign of zero.
This is a counterexample to recovering the geometric side of the cut
from the two rounded arguments.

## Geometry

In Å, let δ = 2⁻⁵², s ∈ {+1, −1}, and choose

* A = (0, 1 + δ, s)
* B = (0, 0, 0)
* C = (1, 0, 0)
* D = (1, −1, s(−1 + δ/2)).

In [AngleCertificate.antt](../roundoff/src/AngleCertificate.antt) the
Boolean is the sign bit of A.z, so `false` denotes s = +1.
The bond vectors are u = B − A, v = C − B, w = D − C.
The exact axis length is 1 Å. Form a = u × v and b = v × w.
Both projections have units Å⁴. The theorem `exact_sides` computes them
as rationals from the stored coordinates.

| Quantity | Exact value | Ordered binary64 |
| --- | --- | --- |
| x = a · b | −2 − 2⁻⁵³ | −2 |
| y = (a × b) · v / ‖v‖ | −s (2⁵² − 1) 2⁻¹⁰⁵ | +0 |

The second product in a.y b.z − a.z b.y has exact value
s(1 + 2⁻⁵³ − 2⁻¹⁰⁵). Its magnitude lies just below the midpoint
between 1 and the next binary64 number above 1. Rounding it first gives
s. Subtracting equal values gives positive zero.

## Contract and host boundary

`frame_identity` forces the entire returned frame from the 19 generated
[dihedral_frame postconditions](../roundoff/src/GradientNative.antt).
It uses finiteness of the explicit sample when recovering word equality
from canonicalized equality. Both calls pass the degeneracy guard.
`native_projection` takes a matching Jacobian receipt and uses its
length field. `realized`, `available` and `collision` supply closed
instances for both frames and all 20 Jacobian postconditions.

The projection follows [geometry.rs](../physics/src/geometry.rs) and
[torsion.rs](../physics/src/torsion.rs) using two separately rounded
products per minor, left-associated `dot3`, and division by the returned
length. The mathematical input pair is written (x, y). The library
call takes (y, x). No proof of host code generation, absence of
contraction, or general library accuracy is included.

## Periodic penalty

Assume the host call `atan2(+0, −2)` produces the binary64 PI word
884279719003555 × 2⁻⁴⁸ radians. This is the explicit external hypothesis
of `through_cut`. The example uses kind 1, zero tolerance and unit
share. With exact arithmetic on this same PI seed, subtracting two
periods of 2 PI / 3 gives exactly minus half a period (`ideal_cusp`).
This comparison isolates period reduction from the loss of side in the
projection.

`folded` checks the represented computation. Dividing PI by the stored
period gives exactly 1.5. Rounding with ties away from zero gives 2.
The signed residual is negative. Its magnitude falls short of the
stored half-period by exactly 2⁻⁵² rad. Both the rational difference
of stored values and the binary64 subtraction are checked.
`realized_ramp` supplies a full five-field receipt, and `nonzero` forces
the same return from any valid receipt.

| Input to the kind 1 ramp | Energy for unit share | Rate per radian |
| --- | --- | --- |
| Folded magnitude | 8601241708833989 × 2⁻¹⁰⁵ | +8601241708833989 × 2⁻⁵³ |
| Stored half-period | 0 | 0 |

The second row is a closed receipt (`at_half`) for the specified flat
branch convention. A cusp has no unique classical derivative. The
certificate makes no general error claim about gradients, ideal
transcendental angles or physical forces. The two exact structures are
off the cut. The PI comparison concerns their shared rounded projection.

## Reproduce

With the pinned sibling toolchain and the registered module, run

```sh
python3 -B -m pytest -q tests/test_angle_certificate.py tests/test_proof_sites.py
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt report --no-cache src/AngleCertificate.antt)
```

The synthetic Python checks independently reduce the projection to
the yz-plane determinant and compare exact fractions. Python's
`math.atan2` only observes the local library. The AnTT file uses the
project's native natural-number extension. Its focused report covers
55 target declarations and 208 dependency modules. Registry mutations
need a direct diagnostic in the named declaration.
