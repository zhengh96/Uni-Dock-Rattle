# Real dot product after ray normalization

[`RayDot.perturb`](../roundoff/src/RayDot.antt) compares the exact real dot
products of two pairs of three-dimensional vectors. Lowercase arguments
$a,b,c,x,y,z$ are represented components embedded in the Dedekind reals.
Uppercase arguments $A,B,C,X,Y,Z$ denote their ideal values. Both groups
are dimensionless. In that order, provide the six ideal magnitude bounds
of one and then six absolute component error bounds of $e=2^{-36}$.

For one axis the real difference is

$$
ax-AX=(a-A)X+A(x-X)+(a-A)(x-X).
$$

The three terms have absolute values at most $e,e,e^2$. Summing the
per-axis bounds gives

$$
|(ax+by+cz)-(AX+BY+CZ)|\le 6e+3e^2\le 2^{-33}.
$$

The estimate allows cancellation and changes of sign. It requires no
unit-length relation between the components. For actual unit rays, the
caller can supply each error from [`RayReal.normalize`](ray-real.md)
after establishing its premises. Rounding of the machine multiplications
and additions in `dot3` contributes a separate error. A claim about which
side of an angular cutoff the program takes also needs a margin argument.

## Directed checks

[The tests](../tests/test_ray_dot.py) use exact fractions. The two unit
rays $(3/5,4/5,0)$ and $(-4/5,3/5,0)$ are orthogonal. Changing their
components by $(-se,se,e)$ and $(se,se,-e)$ for $s=\pm1$ produces the
signed dot product $14se/5-e^2$. Both signs occur inside the bound.

The seven substitutions in `MUTATIONS` have these witnesses. Unspecified
components are zero and stored components equal the ideal ones unless
changed explicitly.

| Alteration | Witness and discrepancy |
| --- | --- |
| Drop the quadratic term in `dot_term` | $A=X=1$, $a=x=1+e$ gives $2e+e^2$ |
| Check the magnitude of $Y$ twice | $Z=16$, $c=e$ gives $16e$ |
| Check $a+A$ in place of $a-A$ | $A=X=1$, $a=-1$ gives magnitude 2 |
| Check the error of $y$ twice | $C=X=1$, $z=1$ gives 1 |
| Exchange $x$ and $y$ | $A=X=1$ gives magnitude 1 |
| Drop $CZ$ | $C=Z=1$ gives 1 |
| Tighten the result to $2^{-34}$ | All six ideal components one and all stored components $1+e$ give $6e+3e^2>4e$ |

The final example is attainable under the component bounds. Its ideal
vectors have length $\sqrt{3}$, so it gives no lower bound on the worst
error for unit vectors.

## Reproduction

Run `python3 -m pytest -q tests/test_ray_dot.py`. For targeted checking
follow the [isolated project instructions](ray-real.md#directed-replay)
with the module and filename `RayDot` and the test file `test_ray_dot.py`.
Run `"$ANTT" report --no-cache --declared -j 1 src` from that project
once for the original and once per single substitution. The test tuples
give the target declaration, original text and replacement. Preserve
each JSON report.

The directed run accepted both declarations and checked 139 modules
including imports with the native natural-number extension and no assumed
declarations. Each substitution returned exit code 1 and
`rejected:user` with a direct `TypeMismatch` on the specified declaration.
This check covers the mathematical module in isolation.
