# Squared length of an explicit hydrogen ray

[RayNorm.squared](../roundoff/src/RayNorm.antt) applies separately to
the donor and acceptor rays in [explicit](../physics/src/geometry.rs).
For six good binary64 endpoint coordinates of magnitude at most 16,384 Å,
let q be the exact sum of squared coordinate differences in Å². Assume
q < 64 Å² and the [nine extracted clauses](../roundoff/src/GradientNative.antt)
of [direction_ray](../physics/src/lib.rt). Let r be the exact value in
Å of the returned length word `out.1`. If r ≥ 2⁻²⁰ Å, then

> |q − r²| ≤ 2⁻⁴⁶ r².

The product r² in the statement is exact. The input cutoff tests q, so
the theorem allows a rounded length of 8 Å. The represented `1.0e-6`
threshold in the explicit branch exceeds 2⁻²⁰ Å. The caller must still
establish the coordinate and squared-distance conditions for each ray.

## Proof

1. [DirectionRay](../roundoff/src/DirectionRay.antt) links the returned
   square and length to their binary64 operations. With s the represented
   sum of squares, [distance_envelope](../roundoff/src/Distance.antt)
   gives |s − q| ≤ 2⁻⁴⁹ q + 2⁻⁹⁵. In particular, 0 ≤ s ≤ 81.
2. `root_band` uses `sqrt_val` and `fl_error` to compare r with the rational
   value passed to rounding. The two root endpoints in `root_squares`
   lie between (1 − 2⁻⁵⁰)r and (1 + 2⁻⁵⁰)r, including root approximation
   slack and the binary64 underflow allowance. Squaring nonnegative
   endpoints gives |s − r²| ≤ 2⁻⁴⁸ r².
3. `combine` uses r² ≥ 2⁻⁴⁰ to absorb the additive term and combines both
   directions of the distance and root inequalities. No intermediate
   distance, root accuracy or unit-vector assumption enters the public
   theorem.

## Reproduction and controls

With the pinned toolchain alongside the checkout, run

```sh
python3 -m pytest -q tests/test_ray_norm.py
cd roundoff
../../toolchain/rattle/build/cargo/release/antt report --no-cache src/RayNorm.antt
```

The [rational tests](../tests/test_ray_norm.py) use exact endpoint
subtraction and exact squaring of the stored result. They retain small
witnesses for four false statements tested with the same checker.

| Changed statement | Witness | Direct rejection |
| --- | --- | --- |
| Final coefficient 2⁻⁵³ | (1,1,0) from the origin rounds √2 up and r² − 2 exceeds 2⁻⁵³ r² | `squared` |
| Require only r > 0 | (9·2⁻⁵⁴⁰,0,0) gives r = 2⁻⁵³⁷ and q/r² = 81/64 | `squared` |
| Use q − r in the error | (1,1,0) gives q = 2 and r close to 1.414 | `squared` |
| Tighten only (1 − 2⁻⁴⁸)r² ≤ s to use 2⁻⁵³ | s = 2, the same √2 rounding | `root_band` |

At `1d871e8` the targeted check accepted three declarations with no holes
or assumed propositions and rechecked 256 imports. All four variants
gave a direct `TypeMismatch` on the indicated declaration. The proof
relies on the native natural-number extension and the pinned IEEE model.
It supplies one length estimate. Normalized axes, angle branch selection,
coordinate derivatives, native execution and their composition need
separate evidence. Verified CPU time share is unmeasured here.
