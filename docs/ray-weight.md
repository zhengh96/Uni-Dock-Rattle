# Explicit angular weight on the guarded ramp

[`RayWeight.transfer`](../roundoff/src/RayWeight.antt) compares the returned
weight with the [same clamped function](../analysis/src/ExplicitDifferential.antt)
used in [`RayPath.derivative`](../roundoff/src/RayPath.antt). The argument
$t$ is the real D-H-A cosine. The width $W=6899914909066481/2^{53}$ is
the exact value of the stored binary64 constant. For $M=2^{-32}$,

$$
\operatorname{RealStable}(t,w,p),\quad -W+M<t,\quad t+M<0
\quad\Longrightarrow\quad
\left|\operatorname{real}(w)-\frac{-\max(-W,\min(0,t))}{W}\right|\le M.
$$

Both weight and error are dimensionless. Supply
`RayWeight.transfer t w p stable lo hi` with the weight and cosine partial
from the same response. [`RayCosine.switch_from_coordinates`](../roundoff/src/RayCosine.antt)
provides `stable` as its second conclusion when its ray and call premises hold.

The proof converts the solver's negative strict order to the two closed
inequalities required by `clamp_inside`. The exact reciprocal identity in
[`RayGain.same_width`](../roundoff/src/RayGain.antt) gives the inverse in
the clamped function. Algebra then gives $(0-t)\,\mathrm{gain}$, the
target of the ramp implication in [`RealStable`](ray-branch.md).
No tolerance is added. The two strict margins are necessary to invoke
that implication. This theorem does not establish the short-ray guards,
identify the winning hydrogen, or measure verified CPU time.

## Witnesses

[The tests](../tests/test_ray_weight.py) use the three points
$D=(1,0,0)$, $H=(0,0,0)$, $A=(-3,4,0)$ in Å. The exact cosine is
$-3/5$. A binary64 calculation using reciprocal multiplication for the
second ray gives a nonzero weight and a strictly positive error below
$M$ against the exact rational response. It distinguishes returning the
slope, adding the reference instead of subtracting it, and negating the
cosine. This is an independent numerical control with no engine calls.

At $t=-W/2$, binary64 weights $1/2\pm M$ and the rounded slope $-1/W$
satisfy `RealStable` and attain error $M$. At $t=-W+M$ the pair $(w,p)=(0,0)$
satisfies all its implications, as does $(1,0)$ at $t=-M$. Each violates
the desired bound if the corresponding equality is admitted. These
counterexamples concern the premise alone. They make no prediction
about the actual binary64 implementation at the margins.

## Targeted reproduction

Use a disposable checkout at `f7a286e` beside the pinned toolchain.
In that copy register `pub mod RayWeight` beside `pub mod RayPath` in
`roundoff/src/Lib.antt` if needed. Set `ANTT` to the absolute release
checker path.

```sh
python3 -m pytest -q tests/test_ray_weight.py tests/test_ray_path.py \
    tests/test_ray_branch.py tests/test_ray_cosine.py tests/test_explicit_differential.py
(cd roundoff && "$ANTT" report --no-cache src/RayWeight.antt > positive.json)
```

The Linux run passed 20 tests. AnTT accepted four declarations, rechecked
284 imports, used the native natural-number extension and reported no
assumed declarations or holes.

For each triple in `MUTATIONS`, replace the unique second field with
the third in a fresh module copy. The targeted run placed the six copies
in separate modules of a temporary sibling project, using the same mounts
as `roundoff` plus `DockRoundoff` at `../roundoff`. Register just those
modules under the sibling's `src/Lib.antt` and run
`"$ANTT" report --no-cache --declared -j 1 src`. The report returned
exit 1 and `rejected:user`. All six modules had one direct `TypeMismatch`
on `transfer` without unadmitted dependencies. The full project audit
and native execution remain separate.
