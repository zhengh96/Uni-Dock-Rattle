# Native comparison at a subnormal torsion threshold

Verified Rattle CPU time share is **unmeasured**. This is an exploratory
UDR-R1 R2 numerical comparison on a previously exposed synthetic panel.
The development results in `d050156` and [TOL01](tolerance-oracle.md)
were known. This is not a holdout or a new release criterion.

## Comparison plan

Replay the same 45 cases as `d050156:bench/height_review.py` on each of
the three experimental Rattle `enum_probe` images below. Keep the
comparison independent of the experimental kernels. Use one 30-second
attempt per request per image. Preserve the raw request, both output
streams, exits, rejected requests and all discrepancies. Use only private
copies after checking the external SHA-256 and the verdict from the same
build. Compare the actual grid and scan results, ordered contacts and
wall trace via the existing [probe reader](../bench/cartesian_enumeration.py).

| Revision | Probe SHA-256 |
| --- | --- |
| `9af70e2` | `2146c016628d71e1e486f02333e2616b116a7d2d08acae29f429a3e7ae141271` |
| `ddef691` | `7d2b6bca7c2d0b9dca0906c6a799c6da4758632cd160e4feb2538eb5918c888a` |
| `f9fa287` | `f36b864770edbcfb763a0740cd4d12e4c2b6e3a09c174e0ab525262878f5dfdf` |

Require the final energy and D.z gradient to match the independently
rounded real reference bit for bit. Also report lost positive energies,
nonzero differences, derivative sign and the previous relative D.z
tolerance of 4 × 10⁻¹⁵ with zero absolute tolerance. Compare separately
to halving the correctly rounded subtotal and to a staged binary64
gradient. These comparisons never replace the single-round test. On
the two newer builds, also compare against the two pinned development
reports after checking case order and reference values.

Check decimal transport independently. Replay the six signed subnormal
values in single-atom wall controls on each image and keep them outside
the 45-case denominator. Require the expected nonzero wall cost and signed
gradient. This exercises the shared scalar reader without directly
observing the parsed torsion operands.

## Inputs and reference

Let $m=2^{-1074}$, $\tau=2^e$, $b=j\tau$ and $z=sk\tau$. The four
points in ångströms are $A=(0,1,0)$, $B=(0,b,0)$, $C=(1,b,0)$ and
$D=(1,-2,z)$. The positive tolerance in radians has the same numerical
value $\tau$. All rows use one penalty with share $2^{24}$ and search
weight $1/2$. Indices start at zero and the rightmost variable varies
fastest within each group.

| Cases | $e$ | $j$ | $k$ | $s$ | Kind |
| --- | --- | --- | --- | --- | --- |
| 00–23 | −1074 | −1, 0, 1 | 3, 5 | 1, −1 | 0, 1 |
| 24–44 | −538, −537, −536, −514, −513, −512, −22 | −1, 0, 1 | 2 | 1 | 0 |

The [reader](../bench/height_native.py) includes the original rational
reference from `d050156` without importing an experimental implementation.
Set $L=2+b$, $t=|z|/L$ and $w=\pi/(2+\mathrm{kind})-\tau$. The projected
pair has $x=-(1-b)L$, $y=(1-b)z$. Its distance from the trans cut is
$\arctan t$. For $h=\max(0,\arctan t-\tau)$ the weighted result is
$E=2^{23}h/w$. When active, $D.z=\partial E/\partial D_z$ equals
$s\,2^{23}L/[w(L^2+z^2)]$. The flat branch gives zero. Consecutive
arctangent sums through degrees three and five and the
[Machin bounds](../bench/fold_check.py) give endpoints that agree on
the side and the nearest binary64 words. There are 31 active rows
and 14 flat rows. The real targets are rounded only at the end.

For a separate rounding check let RN denote nearest-even binary64
rounding. Compare $E$ rounded once with $\mathrm{RN}(\mathrm{RN}(2E)/2)$.
The latter uses an ideally rounded subtotal. The native probe reports
only the weighted total. For the D.z check, form $L$ and $w$ with
ordinary binary64 operations and stored π. Round each product, sum
and quotient separately in `(0.5 * (-s * 2**24 / w)) * ((1 / (z*z + L*L)) * -L)`
and add to zero for an active penalty. For a flat row use rate zero.
The activity in this calculation comes from the rational reference.
These comparisons do not observe the resolver or its fallback directly.

## Observations

Each version accepted all 45 distinct four-atom RD3 requests. The
32 Å cube contains every ligand atom and the single receptor carbon
at (14, 0, 0). There were four indexed queries per case, zero wall
energy and gradient on every row, no internal pairs and no internal
or external contacts. The [probe](../enum_probe/src/main.rt) checks
instrumented against plain Cartesian results and grid against scan.
All 135 replies contained the expected 13 finite binary64 words.
All 14 flat rows per build had a zero field. The 31 active rows had
nonzero D.z of the expected sign, including rows that lost their energy.

Each count below is out of 45. Lost means zero despite a positive
rounded target. The last two columns count matches to the staged
comparisons. Energy and D.z are the first and last returned words.

| Image | Exact E | Lost E | Other nonzero E | Exact D.z | Half of rounded subtotal | Staged D.z |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `9af70e2` | 14 | 6 | 25 | 33 | 14 | 45 |
| `ddef691` | 17 | 14 | 14 | 33 | 18 | 45 |
| `f9fa287` | 31 | 0 | 14 | 33 | 44 | 45 |

* The first image lost cases 24, 27, 30, 33, 36 and 39. The second
  still lost 24 and 27 and turned twelve nonzero discrepancies into
  zeros, all at $k=3$. An increase in exact matches alone hides this
  regression.
* The third image retained every positive contribution. Of the 14
  lost by the second, eight became exact and six differed by one
  binary64 spacing. Across all rows seven energies were one spacing
  high and seven one low. Thirteen differences agree with halving a
  correctly rounded subnormal subtotal. For case 09 the target is
  $4{,}005{,}265m$. The three outputs were $8{,}010{,}530m$, zero
  and $4{,}005{,}266m$. The last agrees with ties-to-even halving
  of $8{,}010{,}531m$.
* Case 42 had the largest absolute energy discrepancy against the
  rounded target in every build. The first was high by
  $9.425\times10^{-17}$ and both later ones were low by one spacing,
  about $2.647\times10^{-23}$. Here the energy is normal. Halving
  the ideal subtotal does not explain the error.
* All three D.z sequences were identical. Only the twelve kind-one
  cases differed from single rounding, each by one spacing. All passed
  the separate relative check. Both later images matched their own
  archived development results on all 45 energy and D.z word pairs.
  Their development subtotals also match the staged multiplication
  by the share, division by the stored width and final unit scaling.
  No native intermediate value was inferred from this agreement.

The 45 requests contain 80 nonzero subnormal scalar tokens, 40 at
$m$, 16 at $-m$ and six each at $\pm3m$ and $\pm5m$. Exact decimal
conversion followed by nearest rounding recovered all intended input
words. Each separate control used one ligand atom displaced by $nm$
from a y wall at zero, with $n=\pm1,\pm3,\pm5$. All 18 controls
returned $10|n|m$ and a y derivative of $10\,\mathrm{sign}(n)$, with
empty contacts and the expected wall trace. This excludes flushing
these tokens to zero on this path through
[`Reader::real`](../physics/src/input.rs). The probe has no input echo.

## Reproduction and retained evidence

Use Linux x86-64, Python 3.12 and a single CPU. The run used Python
3.12.2. Use the comparator at `dcea81e`. Each build root must contain
the recorded full commit in `revision`, the zero build status in
`exit`, `observed/enum_probe` and the corresponding
`project/bazel-out/k8-fastbuild/bin/enum_probe/enum_probe.verdict`.
Retain the originals read-only. Choose a new private output path. The
optional development directory supplies the two pinned JSON files
`ddef691-final.json` and `f9fa287-final.json` from the earlier comparison.
Omit that flag to check the native images alone.

```bash
set -eu
umask 077
python3 -B -m pytest -q tests/test_height_native.py
code=0
python3 -B -m bench.height_native "$DOMAIN" "$HEIGHT" "$SCALE" "$OUT" \
    --development "$LOGS" || code=$?
printf 'Comparator exit %d\n' "$code"
(cd "$OUT" && sha256sum --check --quiet inventory.sha256)
exit "$code"
```

The run exited **1** because every image failed the strict comparison.
A completed comparison returns 2 for rejected requests or failed
controls. Check for the final `summary.json` and retain incomplete runs
separately. The request index SHA-256 is
`7bb2f0a4ce4ef4c118adc3107103c4700ff679681b8cb1662f1598f49085a739`.
The aggregate summary SHA-256 is
`73a099f7788e1d9d91af0c94d78d6e0e2b9d746bbc6d23164294ec6ae6bb38ca`.
The original private inventory SHA-256, including timestamps, is
`9e9a08d84d74404f7c2349bfed44bddf68f8d8b951baa303e3e3ea32278f04cc`.
Only the first two hashes are expected to repeat with the same inputs.

The seven tests exercise the evaluator. The three successful build
statuses and matching verdict bytes identify the observed programs.
This check does not audit the compiler actions, prove the near-cut
algorithm, qualify a release or measure failure rates in real ligands.
None of the experimental kernels is enabled by this comparison.
