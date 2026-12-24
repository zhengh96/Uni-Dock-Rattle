# Direction error in one capped pair

Let the uncapped real energy be $e=b+aw$ with direction weight $w$,
coefficient $a$ and all remaining terms in $b$. Replacing only $w$ by
$v$ gives $e'=e+a(v-w)$. For a hydrogen bond at fixed gap and fixed
contact flags, $a$ is the uncapped partial with respect to the direction
weight. It includes the radial switch. The two evaluations must refer
to the same pair and the same coefficient.

Write $s(x)=10/(10+\max(x,0))$, $C(x)=xs(x)$ and
$P(x,a)=a s(x)^2$. The two energy branches have the same first
derivative at zero. For all real inputs, `RayCap.unit_partial` proves
$|P(e,a)|\le |a|$. With $|w-v|\le\epsilon=2^{-32}$,
`RayCap.variation` gives

$$
|C(e)-C(e')|\le |a|\epsilon,\qquad
|P(e,a)-P(e',a)|\le |a|^2\epsilon/5.
$$

The first factor $|a|$ bounds the change in energy. The second
multiplies the change in the squared cap scale. The global contraction
and sensitivity lemmas in `CappedPairTransfer` cover changes of sign.
The result concerns real arithmetic. Applying it to the engine requires
the weight error, the affine energy identity for the actual pair,
and separate binary64 errors. Derivatives of the direction weight
with respect to coordinates also need their own bounds.

## Independent controls

Run `python -m pytest -q tests/test_ray_cap.py`. The rational reference
uses $10-100/(10+x)$ for positive energy. The following false variants
have exact counterexamples.

| False bound | $(e,a,w,v)$ | Witness |
| --- | --- | --- |
| Half the partial bound | $(-1,-2,0,\epsilon)$ | The partial is $-2$. |
| Energy bound independent of $a$ | $(-1,-2,0,\epsilon)$ | The difference is $2\epsilon$. |
| One factor of $\lvert a\rvert$ in the partial bound | $(-\epsilon/2,2,0,\epsilon)$ | The new energy is $3\epsilon/2$ and the partial changes by more than $2\epsilon/5$. |
| Sensitivity $1/6$ | $(0,-1,\epsilon,0)$ | The partial changes by more than $\epsilon/6$. |

With `pub mod RayCap` in the header of `roundoff/src/Lib.antt`, check
the module from `roundoff` using the pinned
`antt report --no-cache src/RayCap.antt`.
