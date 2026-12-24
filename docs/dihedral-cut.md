# UDR-CUT01 • tiny energy errors can conceal reversed gradients

At five of eight smooth test points for the threefold profile the
native Cartesian D.z component has the opposite sign from the real
derivative. All 30 energy errors are below 2.66 × 10⁻¹⁶ kcal/mol.
The [design](dihedral-cut-plan.md) at eebe0ed deliberately stresses a
branch cut. These are synthetic four-carbon requests. They say nothing
about how often this happens during docking.

## Independent reference

For this unit x axis the two projected rays have (y,z) coordinates
(u,v) and (w,z). Compute X = uw + vz and Y = uz − vw exactly as
fractions of the input words. For X < 0 and small |Y| the angular offset
from the negative real axis is δ = atan(|Y|/(−X)). The angle has
D.z derivative w/(w²+z²) away from the cut. This reference does not
subtract two angles near π. Unit share, SEARCH weight ½ and zero
tolerance give the following local formulas.

| Profile | Weighted energy | Weighted angular slope for Y ≠ 0 |
|---|---|---|
| Planar | δ/π | −sign(Y)/π |
| Threefold | 3δ/(2π) | −3 sign(Y)/(2π) |
| Cosine | (1+cos δ)/4 | sign(Y) sin δ/4 |

At Y = 0 the two piecewise profiles use the zero convention at a cusp.
The cosine is smooth with zero derivative. Multiply the last column
by w/(w²+z²) and compare with the reported Cartesian gradient. The
transcendental reference uses Python binary64 after the exact sign
calculation. Independent high-precision arithmetic confirmed the signs
and threshold decisions. No finite difference spanning a kink is used.

## Results

| Profile | Smooth errors above 10⁻¹² / 8 | Cut errors above 10⁻¹² / 2 | Max absolute D.z error, kcal/mol/Å |
|---|---:|---:|---:|
| Planar | 6 | 0 | 0.1591549431 |
| Threefold | 5 | 2 | 0.4774648293 |
| Cosine | 0 | 0 | 2.64 × 10⁻¹⁷ (upper bound) |

The max error is over all ten inputs per profile. All five threefold
smooth errors above threshold were reversals. After review, a separate
sign check identified one further reversal below threshold for the
cosine, approximately +6.94 × 10⁻¹⁸ versus −1.53 × 10⁻¹⁷.
It did not change any primary classification. The raw field contains
twelve components. This test evaluates D.z only.

For d = 2⁻⁵², t = d/2, Y = −s(2⁵²−1)·2⁻¹⁰⁵. The two signs of s
give opposite exact signs but the rounded arguments reconstructed
from the source are both (X,Y) = (−2,+0). The
[Linux convention for atan2](https://man7.org/linux/man-pages/man3/atan2.3.html)
selects +π at this signed zero. With stored π and period 2π/3, rounding
the quotient to the nearest integer away from zero at ties gives two
turns. The absolute folded displacement falls 2⁻⁵² rad below the stored
half-period. The resulting small positive height selects an interior
slope. The two native D.z components were both −0.2387324146378431.
No rule based only on that rounded argument pair can recover the two
exact signs. An efficient correction will need reliable orientation
information, for example a [filtered determinant](https://www.cs.cmu.edu/~quake/robust.html)
and a small offset in the ambiguous region. This is a research direction,
with no production change in this experiment.

## Evidence and limits

The [driver](../bench/dihedral_cut.py) checks grid and scan agreement
through the native enumeration probe and validates the traces. The
intermediate arguments above are reconstructed. Only the final energy
and gradient words are observed. The real Jacobian estimate and the
[represented ramp contract](strain-ramp.md) do not establish a uniform
error bound across this composition.

```sh
python3 -B -m pytest -q tests/test_dihedral_cut.py tests/test_strain_panel.py
python3 -B -m bench.dihedral_cut "$NATIVE/enum_probe" "$NEW"
sha256sum "$NEW/summary.json"
```

The probe and its verdict match the digest in the plan. The d01471a
incremental build and the fe1abad cold build yielded identical probe
bytes. The latter was copied out before full negative-control
qualification. The first report at d03ba17 had digest
`a6edcb26f71b9614f7e66a5c38f99a24836d87384839b262b82530b0efa6435b`.
The second replay at 696b592 adds the sign flag and otherwise reproduces
it. Its digest is
`c3a20ff4d90214cfd3ae9014d0f33aa3c0d03290f5e8913f1a4d9738d0b753ce`.
The controlled record UDR-20261221-CUT01 includes requests, outputs,
test failures and both probes. Index
`9f1c4905a5f692954258c5ba2ed1404d14fd1cc802d57d0d3f05b396345ff544`.
Verified CPU share is unmeasured. No release or quality claim.
