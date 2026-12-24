# UDR-HEIGHT01 • native energy after tolerance cancellation

This is a development replay. All 31 synthetic TOL01 outcomes for
`1f5e75c` and `9af70e2` were known before implementing `ddef691`.
The analytical series and the 38 OFFSET02 requests were also exposed.
The calculation under test first resolves the strict side using integer
bounds, then divides the scaled residual by the sine of the sum. The
height is rounded before multiplying by the share. The reference
is the independent rational arctangent enclosure from
[TOL01](tolerance-oracle.md). No change to the reference or the inputs
is permitted in this replay.

Require agreement of both native execution paths, all signs for
nonzero reference gradients, the original magnitude checks and absence
of lost representable positive energies. Record every failure, exact
word difference and maximum relative energy error. Distinguish a
subnormal target rounding to zero from loss of a representable height.
Separately replay all 38 OFFSET02 requests, and keep any previous
out-of-domain failures visible. Check the established 1G9V search for
byte identity as a compatibility control. The latter cannot demonstrate
that the changed branch ran.

The probe is built by the pinned Rattle compiler against the experimental
physics module, reusing compiled dependencies. Match the executable to
the verdict before and after replay and retain the action arguments,
input inventory, source and binary digests. This is a diagnostic build.
The proved ramp arithmetic does not establish the floating conversion
in this new helper. The integer comparator, denominator, inverse sine,
caller admission and rounding of the weighted result need separate
checks. A clean replay alone cannot authorize enabling this change.
No CPU time share, accuracy or speed conclusion for docking follows.

## Observations

The first replay used the protocol at `882d6f8`. The second used the
same 31 and 38 requests after delaying the rescaling of tiny rises.
Both experiments included a synthetic 30-case orientation check and an
independent 64-chain, 20-proposal 1G9V search. Each compiled verdict
matched its diagnostic executable. The 1G9V output matched the baseline
byte for byte with digest
`f97efcbd007dab36ebed0fb0e4a82b017d14bb798882b546614dbbd2122884d7`.
This says nothing about new branches exercised on other inputs.

| Experimental source | Probe SHA-256 | TOL01 summary SHA-256 |
|---|---|---|
| `ddef691` | `7d2b6bca7c2d0b9dca0906c6a799c6da4758632cd160e4feb2538eb5918c888a` | `4c81c1c0d1d83bc24335c2d9e078de5b3606b6a37ddf764a30db46edc9976358` |
| `f9fa287` | `f36b864770edbcfb763a0740cd4d12e4c2b6e3a09c174e0ab525262878f5dfdf` | `a80fd8cc35c94263e1364129434b74e2d99b7189f02149ebc324f132d8f068bc` |

The two probes returned identical observation rows on each roster.
TOL01 had 18 compatible active, 12 compatible flat and one skipped
zero result. All nine lost positive energies were recovered. The signed
and magnitude checks passed, yet 15 of 31 energy values and 122 of
372 gradient components differed from single rounding. Define relative
error as absolute difference divided by the larger magnitude, counting
two zeros as agreement. The largest local energy error on that scale was
5.041 × 10⁻¹⁶ rounded upward and the largest gradient error was
3.222 × 10⁻¹⁶ rounded upward. In the two outside cases `adjacent` and
`short-axis`, the computed energy was about three times the reference
of 1.75533 × 10⁻²⁵. An absolute threshold of 2 × 10⁻¹⁴ alone would
conceal this.

All 38 OFFSET02 requests returned finite results with no grid versus
scan disagreement. The extreme-share `cosine` and `underflow` cases
still failed the magnitude checks on four components on each route.
Preserve these negative results. The energy check at a tolerance
midpoint does not cover amplification of a rounded subnormal rise.
Development controls at `c74f4fc` exposed a positive
3,560,236-unit subtotal that became zero before delaying rescaling.
Here one unit is 2⁻¹⁰⁷⁴. The subtotal test applies the search weight
only when checking the final contribution.

Reproduce the original [TOL01](tolerance-oracle.md) and
[OFFSET02](offset-native.md) commands with the indicated experimental
probes, corresponding verdicts and independent digests. These are
historical experimental versions, separate from the default engine.
Controlled archive index digests are
`04ba93a526f1c2c3e3651d19c4c21f3c6ed7596bfabc33e3de611fe77777e289`
(HEIGHT01) and
`fbc649865df3042cc33a4276f40810c6bc2e7af55247fedc5fcb570ffdf87885`
(SCALE01). Neither archive is required to generate the synthetic
reference inputs. The real 1G9V data require separate permission.
