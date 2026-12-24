# From a represented dot product to a real angular branch

[`RayBranch.transfer`](../roundoff/src/RayBranch.antt) takes a Dedekind
real cosine $t$, the exact rational dot product $d$ of the represented
ray components, and the computed binary64 weight $w$ and cosine partial
$p$. Both cosines and the weight are dimensionless. The slope refers to
the cosine argument, before the Cartesian chain rule.

Use the [stored lower threshold](../roundoff/src/ExplicitAngle.antt)
$\theta=-6899914909066481/2^{53}$ and its exact reciprocal width
$g=1/(0-\theta)$. Write $M=2^{-32}$, $E=2^{-33}$ and $D=2^{-46}$.
The premises are $|d-t|\le E$ and
[`DirectionMargin.Stable d w p`](../roundoff/src/DirectionMargin.antt).
The latter already accounts for rounding the ordered dot product with
budget $D$ and applying the represented switch.

| Condition on the real cosine | Guaranteed values |
| --- | --- |
| $t+M\le\theta$ | $w=1$, $p=0$ |
| $M\le t$ | $w=0$, $p=0$ |
| $\theta+M<t$ and $t+M<0$ | $\lvert w+tg\rvert\le M$, $\lvert p+g\rvert\le 2^{-42}$ |

All three cases include finiteness. The flat cases specify numerical
zero without selecting its sign. The proof uses $E+D<M$ to establish
the previous branch conditions. On the open ramp the weight error is at
most $2^{-41}+gE$. The exact stored constant gives $g\le3/2$, leaving
room for the earlier rounding error. The ideal slope is constant there.

The uncovered bands include both kinks. Inside them `RealStable` alone
gives no branch, slope, weight or finiteness guarantee. To use the
theorem for a particular execution, bind both inputs to the same rays,
establish the [geometric dot bound](ray-dot.md) and the represented
switch contract, and handle any short-ray early return separately.
Selection among multiple hydrogens and gradient updates remain outside
this result.

## Counterexamples

[The tests](../tests/test_ray_branch.py) use exact fractions, including
the exact values of binary64 candidates. For ramp witnesses choose $w,p$
by rounding $-dg,-g$ to binary64, then independently check `Stable`.
The following examples distinguish the eight changed statements.

| Change | Values and consequence |
| --- | --- |
| Require zero weight on the low plateau | $t=\theta-M$, $d=t+E$ forces weight one |
| Start the high plateau at $E$ | $t=E$, $d=0$ allows $w=1,p=0$ under `Stable` |
| Decrease the lower ramp margin to $M/8$ | $t=\theta+M/4$, $d=\theta-M/4$ forces a flat slope |
| Decrease the upper ramp margin to $M/8$ | $t=-M/4$, $d=M/4$ also forces a flat slope |
| Tighten the weight error to $E$ | $t=-1/2$, $d=t+E$ gives error greater than $E$ |
| Reverse the target weight sign | The same pair gives a positive weight against a negative target |
| Reverse the slope sign | The same pair gives $p$ within $2^{-42}$ of $-g$, far from $g$ |
| Permit $2^{-31}$ input error | $t=M$, $d=-E$ forces the ramp despite the high-plateau condition |

These are implications about the given premises. In particular, `Stable`
is silent at $d=0$. Its permissive case does not predict the output of
the actual switch at zero.

## Targeted reproduction

Use a disposable checkout with the pinned toolchain as its sibling and
set `ANTT` to the absolute release checker path.

```sh
python3 -m pytest -q tests/test_ray_branch.py
work=$(mktemp -d "$PWD/.ray-branch-XXXXXXXX")
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
for m in Cap Optimization Switch Gaussians Exponential PairResult \
         ExplicitAngle VectorDirection DirectionMargin RayBranch
do
  cp "roundoff/src/$m.antt" "$work/src/"
  printf 'pub mod %s\n' "$m" >> "$work/src/Lib.antt"
done
(cd "$work" && "$ANTT" report --no-cache --declared -j 1 src > positive.json)
```

The isolated run checked 211 modules including imports, accepting 131
project declarations with five in `RayBranch`. Only the native natural
number extension was needed, with no assumed declarations. Replay each
single substitution from `MUTATIONS` in a fresh copy of the temporary
project. Keep separate JSON reports and require exit code 1,
`rejected:user` and a direct failure at `transfer` without unadmitted
dependencies. All eight substitutions met these conditions with
`TypeMismatch` at the intended declaration.
