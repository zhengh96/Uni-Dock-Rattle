# Gaussian restraints across the binary64 range

For displacement d, positive represented variance V and finite represented
amplitude A, the reference energy is A exp(−d·d/V) and its Cartesian
gradient is −2 d E/V. The inputs are differences after binary64 subtraction
and the product of the two weights after multiplication. Finiteness of
each input alone does not guarantee that the difference or product fits.

An unscaled square may round to zero. A scalar derivative can overflow
before multiplication by a small displacement. Conversely the energy, the
unweighted exponential or the scalar derivative can underflow with a
representable gradient. The search checks these cases before using the
ordinary product. If the variance is subnormal or the scalar evaluation
is unsafe, the Rattle kernel uses

* σ = √V and u = d/σ
* t = exp(−u·u/4), p = A t and q = t/σ
* E = p t³ and gradient component −2 uᵢ q t³ A.

The [real derivative proof](gaussian-anchor-math.md) allows independent
evaluation orders per axis. In [the Rattle kernel](../physics/src/lib.rt)
a zero q selects zero gradient. For |A| ≤ 1, the amplitude is applied last.
Otherwise the implementation chooses the following order for each x.

1. When |x| ≤ 1 and either σ ≥ 1 or |p| ≥ 2⁵², compute b = (x p)/σ.
   In the latter case even a minimum nonzero subnormal times |p| has
   magnitude at least 2⁻¹⁰²². In both cases the product cannot exceed |p|.
   Else use b = (x/σ)p. This protects small displacements with small p
   and narrow widths from early rounding.
2. When |b| ≤ 2⁴⁸⁵ use ((−2 b) q) t t. Conditional on 0 ≤ t ≤ 1 and
   σ ≥ 2⁻⁵³⁷, q ≤ 2⁵³⁷ and the product through q is at most 2¹⁰²³
   in magnitude. For larger |b|, compute (b t t)(−2 q).

The [machine contracts](../physics/specs/Lib.antt) specify the rounded
intermediates and each axis under the library exponential contract.
The square root, exponential error propagation, zero guard, host
dispatch, input products and multi-anchor accumulation still need a
joint error bound. The machine and real proofs alone do not provide one.

## Counterexamples and reproduction

An unscaled implementation loses the quarter-variance exponent when
V = 2⁻¹⁰⁷⁴ and x = 2⁻⁵³⁸. With σ = 2⁻⁵¹¹, A = 2⁵² and
(x,y) = (27σ,4σ), the unweighted factor rounds to the smallest subnormal.
Its weighted value then looks normal. With A = 2⁷⁶⁸, V = 2⁻¹⁰⁷⁴ and
x = 39σ even the half exponential rounds to zero while the reference
gradient is approximately −1.494 × 10⁻²⁶⁶. With A = 2⁻¹⁰²¹, V = 2⁵⁵ and
x = 1024 the scalar slope vanishes before multiplication by x.

Three further failures motivated the evaluation order. Let m = 2⁻¹⁰⁷⁴.

* With V = m, x = 38.5 √m and A = `0x1.9673f56ac64bfp+529`, delaying q
  gave −356m instead of −362m, outside the four-unit allowance.
* For A = V = 2¹⁰²² and d = (2⁻⁶⁰⁰, 2⁵¹², 0), normalizing x first
  gave zero instead of the normal derivative near −2⁻⁵⁹⁹ exp(−4).
  The original probe rejected those offsets. Keeping the ligand at
  the pocket centre and changing the target isolates the same displacement.
* At V = 9/16, A = 2¹⁰²³ and x = m, the first fix still returned 75%
  of the correct force. Normalizing x rounded 4m/3 to m. This failed
  on the native b029431 probe despite successful operation contracts.
  V = x = m and A = 1.4 protect the opposite order.

The isolated native fixture calls the full Cartesian method for a single
carbon in an empty pocket with one anchor. A separate 100-digit Decimal
calculation at the represented input compares 166 cases with a 1e-12
relative or four minimum-subnormal absolute tolerance. This gate measures
finite examples only and does not establish docking quality or speed.

```sh
python -m bench.check_narrow "$NATIVE/anchor_probe"
ANCHOR_PROBE="$NATIVE/anchor_probe" python -m pytest -q tests/test_narrow_anchor.py
python -m bench.anchor_extremes "$NATIVE/anchor_probe" "$OUT/grid"
python -m bench.anchor_panel "$NATIVE/dock" "$PLAIN_PANEL" "$OUT/poses"
```

The test `tests/test_narrow_anchor.py` is a private record, not included
in this release.

## Native development evidence

The pinned compiler built eeb2740 by replaying production actions with
cached library inputs. The diagnostic and production executables were
separate. The numerical engine sources are identical at df9f6d5.

| Executable | SHA-256 |
| --- | --- |
| Cartesian probe | `1143abdec1faa3761b8761e82d2ccd942697ddcad21993cd149ae77211dd745a` |
| Production numerical process | `15686a05c597c7c1387772072a232c215ef5d61a86e3f4a995da6f193f648dd6` |

The 166 finite examples passed with maximum relative error 4.791 × 10⁻¹⁴
or less. The exploratory grid crossed 12 variances, 13 absolute weights,
two signs and 82 offsets. All 99,582 finite fields passed the same test.
The largest relative error for normal targets was 5.849 × 10⁻¹³ or less.
2,754 other reference fields rounded to infinity and received no accuracy
credit. Finite neighbors on those rows stayed in the denominator.

Use the archived a9aa303 Astex panel for `PLAIN_PANEL`. The three plain
DOCK3 replies matched byte for byte. The local diagnostic adds an anchor
on site zero shifted by 1 Å along x from the leading plain pose, with
strength −1 and variance 4. A second, synthetic stress input uses target
(0, 2⁵¹², 0), strength 1 and variance 2¹⁰²². Its unscaled square overflows.
Both use bias coefficient one. The replay checks nondecreasing combined
score and recomputes the bias from each returned site coordinate.

| Case | Plain poses | Local poses | Stress poses |
| --- | ---: | ---: | ---: |
| 1G9V | 10 | 10 | 10 |
| 1S19 | 4 | 4 | 5 |
| 2BSM | 10 | 5 | 10 |

The largest absolute difference in reported bias across the 44 restrained
poses was 1.111 × 10⁻¹⁶ or less. This comparison exercises the search and
ranking entry. It does not inspect every trial gradient or establish
pose quality. The changes in pose count are retained. Verified CPU time
share for this build is unmeasured.

The controlled UDR-20261220-ANCHOR01 archive retains the native actions,
older failed attempts, per-field replay and numerical requests. The
manifest SHA-256 is
`ba255b6ab6f8bc24d2fdd69458df94ae30e0e1329777752d6ab30746c0680b5e`.
The manifest lists excluded symlinks. Rebuilding requires the pinned
toolchain and access to the original panel.
