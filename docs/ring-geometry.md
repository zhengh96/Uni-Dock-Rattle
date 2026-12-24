# RINGGEOM01 · ring energy and field on fixed polygons

Verified Rattle CPU time share is unmeasured. Fourteen ordinary
geometries met the [prespecified error test](ring-geometry-plan.md)
in the Rust development export. **The large translation failed** on
both energy and field. These are direct calls to
[`Ring::add_gradient`](../physics/src/objective.rs) from an isolated
diagnostic. The ordinary [enumeration driver](../enum_probe/src/main.rt)
passes no rings and disables bias. Its existing image cannot supply
this evidence.

## Independent calculation

The source computes a centered polygon area, normalizes it, forms a
tangential vector and crosses it with the previous minus next chord.
The [reference](../bench/ring_geometry.py) uses three uncentered signed
projected areas. Translating both arguments in every edge determinant
adds a telescoping sum around a closed polygon. This identity holds
over the reals and does not require equality of the two floating sums.

Write A for this vector of signed double areas, N = A·A and R = A_z²/N
for the squared alignment with +z. At a single vertex and coordinate,
A(p + t e) is affine in t because the other end of every incident edge
is fixed. Compute D = A(p + e) − A(p) with exact rationals. Then

\[
R' = (2 A_z D_z - 2 R A\cdot D)/N.
\]

For m members and centroid offset u, take d′ = u_axis/(m |u|) at
positive distance. For all active fixtures the exact distance equals
the midpoint. With the selected parameters E = −3R/2 and
E′ = 3(R d′ − R′)/2. The cusp at zero distance uses d′ = 0 by
convention. The area gate uses the exact square of the **stored**
binary64 threshold. Its equality case checks the selected branch.
Neither boundary claims differentiability. For the original pentagon,
A = (−7,−7,18) and D = (−4,−1,0) for the first vertex's z coordinate.
The three summed gradients are (R/2, R, R).

Each geometry has two calls. The first starts from zero and the second
from distinct nonzero priors, with an untouched sentinel including −0.
Check every final component against the rational derivative plus the
prior. Also check that adding the observed increment to the prior
once reproduces the final word. This second check can catch a regrouped
sum even if both results lie inside the absolute error threshold.

## Development evidence

Plan and tests `a597fc24` produced four failures and ten fixture errors
before the module existed. At `2c0c24e8` all 14 targeted and 18 research
checks passed on one Linux CPU with Python 3.12.2 and Rust
1.99.0-nightly (d453bdd8f). The tests check that the stress result is
retained. A successful replay permits a failed stress criterion and
records it explicitly in `rows.stress.within`.

| Population | Energy maximum | Increment maximum | Final field maximum |
| --- | ---: | ---: | ---: |
| 14 ordinary geometries | 3.041 × 10⁻¹⁶ | 1.008 × 10⁻¹⁶ | 2.050 × 10⁻¹⁶ |
| 1 stress geometry | 0.499154 | 0.128352 | 0.128352 |

Values are rounded upward. The threshold is 2⁻⁴⁰. For the last case,
all input points and the target translate exactly by 2⁵² + 1 on x.
Replaying the ordered x sum and multiplying by the stored reciprocal
gives 4503599627370498 instead of the exact centroid 4503599627370497.
The offset changes from (1,2,2) to (2,2,2), so the sigmoid moves away
from its midpoint. This extreme synthetic translation refutes an
unconditional floating translation-invariance claim. It gives no
estimate of the error frequency in molecular workloads.

The development capture used the following SHA-256 digests.

| Object | Digest |
| --- | --- |
| Plan | `009bcf255a2c229c4087a10675f28ce27e26edcbe750e1b3459ed207dad77a7c` |
| Diagnostic main.rt | `2dd0caa9be0a18d904c72dac57ea299fb845044ef4a3ccc2b82f286e9182daed` |
| Development executable | `d49c42489777f4c595b321bc07c31d9de80fea60a4a01dc375b65a02288d65b3` |
| 30 input rows | `103b12a2db7474547d0cd002217c0a955d97f87ccf4efc43c075787ea789593f` |
| 30 output rows | `f321c59592167c57fbbf7605cefc4cdb8984878891b14f6518a976bc93033ee4` |
| Development summary | `bf6a7e789b1e733ab720485532c067e1f8a7a0d84ee09d9681ef72fd77a5d665` |

The [test harness](../tests/test_ring_geometry.py) compiled a second
copy at a different path and reproduced both streams. The following
separate, disposable edits to `physics/src/objective.rs` each used
the same request bytes. All five processes exited 0. The independent
checks rejected their responses.

| One edit at a time | First rejection |
| --- | --- |
| Exchange the arguments of `cross(tangent, chord)` | five, rational error |
| Omit `shared` | five, rational error |
| Omit incoming `g[i]` | five, field word 0 |
| Change the area gate to `<=` | equal, rational error |
| Add `shared` to `g[i]` before the tilt | five, field word 9 |

## Replay

Use a fresh output directory name on an executable filesystem.
The development tests build a temporary copy, load the production
modules from `physics/src` and use `scripts.dev_dialect.render` for
the numerical function bodies. To repeat a source mutation, apply
one edit in a disposable export and run the same actual-call test.

```sh
python3 -B -m scripts.research skills
python3 -B -m pytest -q tests/test_skill_discovery.py tests/test_ring_geometry.py
python3 -B -m bench.ring_geometry export "$TEMP/main.rt"
```

For an official diagnostic, replace only `enum_probe/src/main.rt`
in an isolated build export with the generated file. Build the normal
enumeration target using the pinned official toolchain, saving the
compiled entry, physics inputs, compiler actions, verdict and actual
exit status independently. Repeat after any change to the ring write.
Use an independently verified image digest from that build.

```sh
python3 -B -m bench.ring_geometry replay "$PROGRAM" "$SHA256" "$OUT" --verdict "$VERDICT"
```

Replay checks the program digest and, when supplied, equality of the
verdict bytes. It saves the request, stdout, stderr and exit status
before checking the full response. Review the error fractions and
stress flag in `summary.json`. Compare streams across builds only when
the input digest matches. A matching image and verdict alone do not
establish source or compiler provenance. A Rust preview has no Rattle
verdict and must be identified separately. This study does not cover
RD3 parsing, bias dispatch, sigmoid parameters away from the exact
midpoint, docking quality, speed or a machine proof of the gradient.
