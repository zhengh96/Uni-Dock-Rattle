# Normalizing a ray with an irrational length

[`RayReal.normalize`](../roundoff/src/RayReal.antt) bounds one component of
a normalized ray. Let $q$ be its exact squared length in Å² and $x$ one
signed displacement in Å, both computed mathematically from stored
coordinates. The computed length $r$ and normalized component $u$ are
rational values represented by finite machine numbers. Write $b_k=2^{-k}$.
The upstream obligations are

$$
r\ge b_{20},\qquad |q-r^2|\le b_{46}r^2,\qquad |ur-x|\le b_{37}r.
$$

The true length $t$ and component $v$ are Dedekind reals. For every
$t\ge0$ with $t^2=q$ and $vt=x$, $|v|\le1$, the result is

$$
|t-r|\le b_{46}r,\qquad |u-v|\le b_{36}.
$$

The length tolerance scales with the computed length. The component
tolerance is absolute, including near zero. First use
$r|t-r|\le(t+r)|t-r|=|q-r^2|$. Then expand
$(u-v)r=(ur-x)+v(t-r)$. Both steps cancel only the positive $r$.
The equations can therefore use $t=\sqrt 2$ for the ray $(1,1,0)$.

The caller must establish the residuals, bind $q,x$ to the same ray and
supply its real geometry, including $|v|\le1$. The theorem does not
establish which ray the host selects, stability of a length or angular
guard, a gradient error bound, or execution in a released binary.

## Independent checks

[`test_ray_real.py`](../tests/test_ray_real.py) uses exact fractions for
both residuals and a 110-digit decimal square root for signed diagonal
examples and the boundary cases. It lists six single changes to the
statement in `MUTATIONS`. Each changed statement fails for a mathematical
reason independent of the proof text.

| Change | Witness |
| --- | --- |
| Allow $r=0$ | $r=t=q=x=v=0$, $u=1$ |
| Admit the negative root | $r=q=x=u=1$, $t=v=-1$ |
| Replace $ur-x$ by $ur+x$ | $r=q=x=t=v=1$, $u=-1$ |
| Allow $\lvert v\rvert\le4096$ | $r=1$, $t=1-b_{47}$, $q=t^2$, $v=4096$, $x=u=vt$ gives error $b_{35}$ |
| Tighten the length bound to $b_{47}r$ | The joint residual witness below |
| Tighten the direction bound to $b_{37}$ | The same witness |

Take $r=1$, $x=1-b_{47}-b_{96}$, $q=x^2+b_{49}^2$, $u=x-b_{37}$.
Exact squaring gives $1-b_{46}\le q<(1-b_{47})^2$. Thus
$0<t<1-b_{47}$ and $x<v=x/t<1$, violating both tighter bounds.
These witnesses test what follows from the premises. They need not all
arise from a correctly rounded implementation.

## Directed replay

Use a disposable checkout with the pinned sibling toolchain. Set
`ANTT` to the absolute path of its release checker. A temporary sibling
of `roundoff` preserves the project's relative mount paths while limiting
the check to this module and its dependencies.

```sh
python3 -m pytest -q tests/test_ray_real.py
work=$(mktemp -d "$PWD/.ray-check-XXXXXXXX")
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
cp roundoff/src/RayReal.antt "$work/src/"
printf '%s\n' 'pub mod RayReal' > "$work/src/Lib.antt"
(cd "$work" && "$ANTT" report --no-cache --declared -j 1 src > positive.json)
```

For each substitution in `MUTATIONS`, start from the unchanged file and
replace the unique occurrence in the temporary copy. Rerun the same
checker command with a distinct output file. Require exit status 1,
`rejected:user` and a direct rejection of `normalize` with no unadmitted
dependency. The targeted replay accepted four declarations and checked
142 modules including imports. All six variants produced `TypeMismatch`
on `normalize`. The trust report lists the native natural-number extension
and no assumed declarations. The full project check remains separate.
