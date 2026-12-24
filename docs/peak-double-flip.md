# PEAKFLIP01 · Endpoint directions at a central threefold peak

## Synthetic regression plan

At `4eb0364e`, the proposed restoration checks the exact side of the
threefold peak. Challenge the separate premise that the stored angular
Jacobian has the correct sign. Both rounded normals can point backwards
even when their dot product is positive. This is an open algebraic
counterexample search within UDR-R1, with no molecular data, timing
or blind comparison.

Let $e=2^{-52}$ and $k=\pm 2^{-114}$. Use exactly these two families
and both signs, scaling every component below by $M$.

| Family | $s$ | $M$ | $d$ |
|---|---|---|---|
| Original | 1 | $2^{13}$ | $3\cdot2^{-55}$ |
| Bounded coordinates | 2 | $2^{12}$ | $7\cdot2^{-55}$ |

$$
A=(-3-2e,-s-se,0),\quad B=(0,-d,0),\quad C=(3,s,0),\quad
D=(-2e,-se+d,k).
$$

Use kind 1, tolerance 0, share 1, weight 1/2, four distinct destinations
and an all-positive-zero incoming field. Derive both endpoint signs
using exact rational operations on the submitted coordinates. Check the
frame threshold and central branch and lower-bound each true weighted
endpoint magnitude by $10^{11}$ per Å. Confirm that both returned
endpoint Jacobian z components have reversed signs. While this reversal
persists, require the historical saturated rate and all twelve original
+0 writes, without altering the energy. Preserve all four failures or
successes. The nearby regular-frame controls in the existing prefix
suite must still pass. Do not extrapolate these nearly collinear,
very long synthetic bonds to a frequency in molecules.

## Why both endpoint signs reverse

Use $u=B-A$, $v=C-B$, $w=D-C$, $a=u\times v$, $b=v\times w$.
The exact z components on the stored coordinates are

$$
a_z=b_z=M^2(-se+6d+2ed)>10^{-8}.
$$

The first normal has no x or y component. Thus $X=a\cdot b>0$ and
the sign of $Y=(a\times b)\cdot v$ is the sign of $k$.
The rational test checks $2^{110}Y^2 < (v\cdot v)X^2$, so the true
angle is strictly between zero and $2^{-55}$ radians in magnitude.
At this central threefold peak the real angular derivative is
$-3\operatorname{sgn}(k)/\pi$. The two z derivatives of the angle
are $-|v|a_z/(a\cdot a)$ and $|v|b_z/(b\cdot b)$. The lower bounds on
the weighted effects use $3/(2\pi)>21/44$ and squared rational
inequalities. They do not use the angle reported by a host math library.

In binary64 the y differences round to $M(s+se)$, $Ms$ and $-M(s+se)$.
Multiplying $s+se$ by 3 gives a midpoint, rounded to $3s+4se$.
The two computed normal z components are therefore $-2seM^2$.
Each rounded square still passes the degeneracy check. Both the exact
and rounded normal dot products are positive. A correct side choice
alone cannot justify restoring the angular rate through this Jacobian.
The intermediate arithmetic here is reconstructed. The probe directly
reports the Jacobian, effective rate, energy and full output field.

## Development result at 4eb0364e

All four regressions failed the requirement of zero additional writes.
For positive $k$ the effective rate was −0.9549296585513721. Both
negative mirrors reversed all three signs as predicted.

| Family | Observed A.z | Observed D.z | Real A.z, approximate | Real D.z, approximate |
|---|---:|---:|---:|---:|
| Original | −4.15032e11 | +4.15032e11 | +6.64051e11 | −6.64051e11 |
| Bounded coordinates | −4.73209e11 | +4.73209e11 | +5.82411e11 | −5.82411e11 |

The tested development fixture compiles the production host and the
Rust-dialect expansion of the [prefix driver](../bench/strain_prefix.rt).
For the additional control, a temporary copy of that driver calls
[`original_row`](../physics/src/torsion.rs) both incrementally and in
the independent replay of each prefix. The production source stays
unchanged. On the same packets every control returned +0 rate and
twelve +0 field entries. Energy, subtotal, row status and all twelve
Jacobian words agreed between the two programs. Suppressing recovery
here avoids adding the reversed effects. It leaves the true nonzero
derivative unresolved.

Run from the engine root in the development environment. Of the tests
named below only `tests/test_skill_discovery.py` is included in this release. The
others, and the test modules imported by the script that follows,
are private records, not included in this release.

```sh
python3 -B -m pytest -q tests/test_peak_double_flip.py
python3 -B -m pytest -q tests/test_strain_prefix.py tests/test_peak_tilt.py tests/test_skill_discovery.py
```

The original second command, which also included the private skill-integrity tests, passed 52 tests. To repeat the four cases with an
independently built probe, feed each packet to a fresh process and
check its 28 output words. The same assertion is expected to fail at
the affected revision.

```python
from pathlib import Path
import sys
from tests.test_peak_double_flip import request, verify
from tests.test_strain_prefix import prefix_words

failures = []

for bounded in (False, True):
    for side in (1, -1):
        data = request(side, bounded)
        row, = prefix_words(Path(sys.argv[1]), data)
        try:
            verify(data, side, row)
        except AssertionError as error:
            failures.append((bounded, side, str(error)))
if failures:
    raise AssertionError(failures)
```

These observations do not verify native execution, determine a CPU time
share or establish general accuracy. They cover the original computed
Jacobian. A future replacement of that Jacobian would require a fresh
comparison with the same exact reference, including magnitude.
