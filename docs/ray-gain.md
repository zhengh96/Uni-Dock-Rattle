# Inverse-length gain on the explicit angular ramp

[`RayGain.bridge`](../roundoff/src/RayGain.antt) bounds how much a length
perturbation changes the signed angular gain in Å⁻¹. Use the represented
width $w=6899914909066481/2^{53}$. The exact rational identity
`same_width` checks that [`ExplicitGain.width`](../roundoff/src/ExplicitGain.antt)
times the positive [`DirectionMargin.gain`](../roundoff/src/DirectionMargin.antt)
is one. Write $s=-1/w$ for the negative slope.

Let $r$ denote the rational value of the computed ray length in Å.
Let $q>0$ be the exact squared length in Å² and $t=\sqrt{q}$ the
Dedekind real length. The two gains are

$$
p=\operatorname{ExplicitGain.ideal}(r)=-1/(wr),\qquad
k=\operatorname{RayGain.gain}(q)=s/\sqrt q.
$$

The theorem takes $r\ge 2^{-20}$ and $|t-r|\le2^{-46}r$. It proves
$|p|\le1{,}500{,}000$ and $|p-k|\le2^{-24}$. It imposes no rationality
condition on $t$ or upper bound on $r$.

The proof first establishes $pr=s$, so $|p|r\le137/100$. Separately,
`gain_identity` proves $kt=s$ at every positive $q$. Subtraction gives
$(p-k)t=p(t-r)$. The error is at most
$1{,}500{,}000\cdot2^{-46}/(1-2^{-46})$, since $t\ge(1-2^{-46})r>0$.
The checker cancels the true length only after proving positivity.

This result covers the change from the represented length to the true
one. It assumes the length bound, which [`RayReal.normalize`](ray-real.md)
can provide under its own premises. The caller must bind both lengths to
the same ray and establish the active angular branch. Machine arithmetic
for the gain, perturbations of direction components and the cosine, and
subsequent gradient updates are separate obligations.

## Independent witnesses

[`test_ray_gain.py`](../tests/test_ray_gain.py) uses exact fractions for
the envelope endpoints and 110-digit decimal arithmetic for the irrational
length $\sqrt 2$. Write $m$ for the binary64 value of `1.e-6`. For rows
specified by a positive $t$, take $q=t^2$.

| Alteration | Distinguishing case |
| --- | --- |
| Substitute the decimal width | $0.76604444$ as an exact decimal differs from $w$, so its product with $1/w$ differs from one |
| Change the sign of $k$ | $q=1$ gives $kt=-s$ |
| Omit the inverse length | $q=4$ gives $kt=2s$ |
| Extend the identity to zero | $q=0$ forces $kt=0$ while $s\ne0$ |
| Halve the radius floor | $r=t=2^{-21}$ gives $\lvert p\rvert>1{,}500{,}000$ |
| Allow relative length error $2^{-44}$ | $r=m$, $t=m(1-2^{-44})$ gives error above $2^{-24}$ |
| Tighten the magnitude bound to 1,300,000 | $r=t=m$ exceeds it |
| Require gain error at most $2^{-26}$ | $r=m$, $t=m(1\pm2^{-46})$ violates it for either sign |
| Negate the represented gain | $r=t=1$ gives a discrepancy of $2/w$ |

The extreme residuals distinguish statements about the permitted input
envelope. They do not establish that a production ray attains either
endpoint.

## Directed replay

Use the pinned sibling toolchain and an absolute release checker path in
`ANTT`. From a disposable checkout run the following commands.

```sh
python3 -m pytest -q tests/test_ray_gain.py
work=$(mktemp -d "$PWD/.ray-gain-XXXXXXXX")
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
for m in Cap Optimization Switch Gaussians Exponential PairResult \
         ExplicitAngle VectorDirection DirectionMargin ExplicitGain RayGain
do
  cp "roundoff/src/$m.antt" "$work/src/"
  printf 'pub mod %s\n' "$m" >> "$work/src/Lib.antt"
done
(cd "$work" && "$ANTT" report --no-cache --declared -j 1 src > positive.json)
```

The targeted check admitted six declarations in `RayGain` and 144 across
the selected project modules. It checked 212 modules including imports
with only the native natural-number extension and no assumed declarations.
For each `MUTATIONS` tuple, change the unique source fragment in a fresh
copy, run the same command, and keep a distinct report. Require exit
code 1, `rejected:user` and a direct failure of the named declaration
without an unadmitted dependency. All nine variants returned
`TypeMismatch` at the intended declaration.
