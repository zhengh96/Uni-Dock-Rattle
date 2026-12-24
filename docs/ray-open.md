# Which explicit angular derivative branch is selected?

[`geometry::explicit`](../physics/src/geometry.rs) first rejects a ray
whose rounded length is below the stored minimum. After that test the
caller obtains the weight and cosine partial and compares the **partial**
to floating-point zero. A zero partial returns a constant direction.
Otherwise the caller evaluates `explicit_tangent`.

[`RayOpen`](../roundoff/src/RayOpen.antt) derives that IEEE comparison
from [`RealStable t w p`](ray-branch.md). Here $t$ is the real cosine,
$w$ is the returned weight, and $p$ is its returned cosine partial.
Let $M=2^{-32}$ and $\theta=-6899914909066481/2^{53}$. The open
inequalities use the same weak strict order as `RayBranch`, defined by
negating the reverse non-strict order.

| Declaration | Condition | Consequence |
| --- | --- | --- |
| `active` | $\theta+M<t$ and $t+M<0$ | $\lvert t\rvert\le1$ and the zero comparison is false |
| `full` | $t+M\le\theta$ | The comparison is true at weight one |
| `empty` | $M\le t$ | The comparison is true at weight zero |

On the open ramp the returned partial is finite and within $2^{-42}$
of $-1/(0-\theta)$. The checker evaluates the rational separation of
this interval from zero. The finite IEEE comparison lemma then excludes
both signed zeros. The same lemma in the other direction covers the
plateaus, where only the numerical value of the partial is fixed.

The argument is conditional on reaching the comparison with the given
outputs. It does not verify the host control flow, the two length tests,
selection among several donors, or the three gradient writes. The two
transition bands have no decision guarantee from `RealStable` alone.

## Counterexamples and replay

[The tests](../tests/test_ray_open.py) compare fractions at the represented
threshold and exercise both signs of zero. At $t=-3/4$ use the binary64
roundings of $-t/(0-\theta)$ and $-1/(0-\theta)$ for $w,p$. These satisfy
the ramp bounds, have $\lvert t\rvert>1/2$ and exclude either zero.

The eight single changes in `MUTATIONS` have distinguishing inputs.

| Alteration | Witness |
| --- | --- |
| Close either ramp endpoint | At $t=\theta+M$ or $t=-M$ the premises of all three `RealStable` implications are false. Choose $p=0$. |
| Tighten the magnitude to one half or predict a zero partial on the ramp | The $-3/4$ example violates both changes. |
| Test the weight on the full plateau | At $t=\theta-M$ the weight is one and the partial is zero. |
| Remove the margin on either plateau | At $t=\theta$ or $t=0$, `RealStable` alone permits $p=1$. |
| Demand the positive zero representation on the empty plateau | At $t=M$, $w=0$ and $p=-0.0$ satisfy the flat specification. |

The examples in uncovered bands describe the weakness of a premise.
They do not predict that the executable returns arbitrary values.

Use the pinned checker and a disposable checkout with its sibling
toolchain. Set `ANTT` to the absolute checker path.

```sh
python3 -m pytest -q tests/test_ray_open.py tests/test_proof_sites.py
work=$(mktemp -d "$PWD/.ray-open-XXXXXXXX")
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
for m in Cap Optimization Switch Gaussians Exponential PairResult \
         ExplicitAngle VectorDirection DirectionMargin RayBranch RayOpen
do
  cp "roundoff/src/$m.antt" "$work/src/"
  printf 'pub mod %s\n' "$m" >> "$work/src/Lib.antt"
done
(cd "$work" && "$ANTT" report --no-cache --declared -j 1 src > positive.json)
```

For each tuple, substitute its single expression in a fresh copy and
keep a separate report. Require exit code 1, `rejected:user`, and a
direct rejection of the named declaration without unadmitted dependencies.
The directed positive report accepted seven declarations in `RayOpen`,
138 in the selected modules and checked 212 modules including imports.
It used the native natural-number extension and no assumed declarations.
Each of the eight variants failed with `TypeMismatch` directly at its
intended declaration, with no unadmitted dependencies.
