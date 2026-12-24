# UDR-TOL01 · Real tolerance decisions on represented coordinates

## Exploratory design

UDR-OFFSET02 exposed both false activation and lost slopes at a nonzero
tolerance. This independent numerical reference takes the four stored
binary64 points and a stored positive tolerance in radians. It uses no
observed angle, normal, host branch, approximate equality test, atan or
atan2. Its scope is the piecewise potentials near the negative axis.
The unit weight share in most cases and the exceptional maximum share
are specified per input. The search multiplier is 1/2.

1. Use exact rational polynomial geometry and enclose the local angle by
   integer square roots and alternating remainders. Report an unresolved
   comparison when the bounds straddle the tolerance. Distinguish the
   comparison from the frame skip and final rounding decisions.
2. Check both signs and the nearest tolerances around an oblique non-unit
   axis. Exercise nonzero axial projections, reflection, translation and
   cancellation. Preserve the exposed positive-tolerance examples from
   the offset review, including small normals. Include a positive
   subnormal tolerance and a coplanar control.
3. Export synthetic RD3 inputs, exact witness intervals and the expected
   branch. Report weighted energy and twelve gradient words only when
   the reference supports them. A zero inserted for an unresolved
   comparison, a missing slope, an extra slope or a reversed sign
   invalidates a claim of correct branch selection. A branch may be
   unobservable from the output alone. Do not infer a correct decision
   from a rounded-zero energy.

No native run, molecular inputs, change to the engine, verification
coverage measurement or docking quality claim is part of this reference.

## Definition and decision

Call `bench.tolerance_oracle.enclose(points, tolerance, bits=160)` on
four triples A, B, C, D. Finite Python floats denote their exact represented
values. Integers must be exactly representable in binary64. Reject invalid
values and nonpositive tolerances. Let

* p = A − B, v = C − B and r = D − C
* q = v·v, T = (p × r)·v and X = q(p·r) − (p·v)(r·v)
* t² = qT²/X² and δ = atan(t) for t ≥ 0.

These polynomials use exact fractions, including for the subtractions.
The signed dihedral is atan2(T√q, X). The local distance from the cut
is δ when X < 0. Both piecewise profiles are near their minimum here.
The oracle requires nondegenerate geometry, X < 0 and t² ≤ 1/16.
It returns `unresolved` outside this domain. This domain covers the
intended small offsets and extends beyond the host switch. It makes
no assertion about whether the implementation entered that branch.

The integer square root of floor(t²/s²) gives a lower endpoint in
units of a power-of-two step s. Adapt s to the exponent of t².
Unless the lower endpoint squares to t², one more step is an upper
bound. This also works when the real ratio is smaller than the least
positive binary64 input. For each nonnegative endpoint u, adjacent
partial sums of the alternating series for atan(u) enclose the result.
Stop when the next term is at most u × 2⁻ᵇⁱᵗˢ in magnitude. Monotonicity
gives rational bounds L and U for δ. The bits parameter controls the
grid and the relative stopping condition. It is not a claim of correct
rounding to that many bits.

For the represented tolerance τ return `active` if τ < L, `flat` if
U ≤ τ, and `unresolved` otherwise. Return the exact sign of T separately.
The independent frame flag compares the minimum of q and the two exact
squared normal lengths to the represented threshold 1e−16. This target
can differ from a rounded frame check near the threshold. A nonzero
mathematical angle can be active even on a skipped frame.

## Field reference

`expected(points, tolerance, kind, share, bits=160)` accepts kind 0 or 1,
a tolerance below the corresponding stored half period and a nonnegative
share. Use H = π/(2 + kind) with real π bounded by the existing
[Machin sums](../bench/fold_check.py). On the active side set
E = share (δ−τ)/(H−τ) and rate = −sign(T) share/(H−τ).
For each Cartesian coordinate differentiate the two projected polynomials.
The identity used by the checker is

    √q dφ = [X (q dT + T dq/2) − q T dX] / (X² + q T²).

The returned target is E/2 followed by the twelve entries of
rate × dφ/2, in A.xyz through D.xyz order. A resolved flat, exactly
skipped or zero-share case returns thirteen zeros. Otherwise both ends
of every rational range must round to the same finite binary64 value.
Signed zeros compare equal. If either the angle decision or final rounding
is unresolved the reference is null and the reason is explicit. A resolved
branch with an unrepresentable gradient remains distinguishable from an
unresolved branch. The field describes an isolated, half-weighted real
potential. It imposes no universal tolerance on a floating-point engine.

## Export and independent checks

```sh
taskset -c 6 nice -n 18 python3 -B -m pytest -p no:cacheprovider -q \
    tests/test_tolerance_oracle.py tests/test_offset_review.py tests/test_offset_native.py
taskset -c 6 nice -n 18 python3 -B -m bench.tolerance_oracle "$FRESH_DIRECTORY"
```

The CLI refuses an existing directory. Save the printed SHA-256
independently. The `expected.json` file records the four points, profile,
share, tolerance, grid flag, request digest and expected fields under
`rows[name]`. The two angle bounds each use a pair of hexadecimal integers
for numerator and denominator. Each `name/request` contains a complete
RD3 input. Verify each digest against the manifest before replay. The
lone receptor contributes nothing, all ligand sites lie inside the box
and there are no internal pairs. Two long-arm examples force the scan
by extending y beyond the tick range. For other cases a grid and all
four lookups are expected. Compare failures and the full row trace when
replaying. Keep the original request bytes immutable.

At `be26551` the 31-case export has digest
`86484a20851dc16a5389a9583f4f7d864a63a2952fed8ec8f72cd48e4bf486e9`.
The 14 prior positive-tolerance requests are byte-identical to their
OFFSET02 grid inputs, or to the wide scans for the two long arms.
Their 13-value targets agree with the earlier axis-specific formula.
The new cases include 12 oblique rows, two cancellation controls, one
exact cut and two subnormal tolerances. There are 18 active and 12 flat
retained frames, plus one mathematically active but skipped frame.
The default precision resolved all 31 field targets. A deliberately
coarse test remains unresolved. All 25 tests passed on Linux x86-64.

For the oblique cases BC = (1,1,1), both axial projections are nonzero
and t = 2⁻²⁶/√3. Squaring the positive rational bounds t − t³/3 and
t − t³/3 + t⁵/5 independently separates the adjacent tolerances
`0x1.279a74590331cp-27` and `0x1.279a74590331dp-27`. The first is active,
the second flat. For positive z perturbation, kind 0 and unit share,
the weighted D.z derivative changes from 0.1837762994804662 to zero.
The reflected perturbation negates the nonzero value. A second calculation
using projected end vectors and axial corrections checks all four
Cartesian triples for both kinds and signs.

## UDR-TOL01 native comparison design

The exposed 31-request export above is immutable. Compare the original
offset treatment at `1f5e75c` and the guarded treatment at `9af70e2` on
those exact bytes. The 14 old requests and their previous controls are
known. The remaining geometries are synthetic development inputs. This
is an exploratory comparison. A new program must match its own verdict
and an external executable digest before launch. Preserve a separate
attempt directory per program with all source and request digests,
original request bytes, both output streams, status and comparison.
Allow one 30-second attempt per row. Keep every rejection and timeout.

Compute a common geometric stratum using the exact input rationals.
Before testing the local slice, report exact skips and unresolved angles
separately. The comparison slice requires 1 ≤ q ≤ 4, −4096 ≤ X ≤ −1/8,
|T| < 2, qT² ≤ X²/2⁴⁰ and share ≤ 2²⁴. Score all other retained rows
as a separate stratum with the same criteria. This ideal stratum
approximates the host guards. Internal decisions and fallback are not
instrumented. Do not remove inconvenient rows after examining results.

Require the declared routes, exact empty contact lists and the full
wall trace. Compare each finite energy and gradient word with the frozen
target. For each field retain numeric equality, signed direction including
zero, and both absolute and relative errors. Use the OFFSET02 alarm
if both absolute and relative tolerances of 2×10⁻¹⁴ are exceeded, with
relative error scaled by the larger absolute magnitude. Record a lost
positive energy even below that threshold.

For these isolated rows, a flat or skipped target must give zero energy
and gradient. A retained active target with nonzero expected gradient
must produce a nonzero gradient and a strictly positive dot product with
the reference field. Negative projection indicates reversal, zero projection
with nonzero values leaves direction unresolved. A surviving sign check
does not establish the actual internal branch. Report rounded energy loss,
per-axis sign discrepancies, unresolved fields, threshold violations and
probe exits independently. A single rejection, observable branch error
or magnitude alarm blocks an unconditional pass. An unresolved result
cannot certify agreement. Report losses in the previous version even
when the next version recovers them. No sampling or throughput claims.

### Replay a single supplied image

Use `9897d63` of the [native comparator](../bench/tolerance_oracle_native.py).
Use the same `expected.json` and its unmodified sibling request directories
for both arms. Give each invocation a fresh output directory outside the
input directory. Use the observed executable, its compiled verdict and an
independent digest from the build record. The program and verdict must
match byte for byte. The comparator executes an isolated read-only copy.

```sh
taskset -c 6 nice -n 18 python3 -B -m pytest -p no:cacheprovider -q \
    tests/test_tolerance_oracle*.py tests/test_offset_*.py
taskset -c 6 nice -n 18 python3 -B -m bench.tolerance_oracle_native \
    "$EXPORT/expected.json" "$PROGRAM" "$VERDICT" "$ELF_SHA256" "$DEST"
sha256sum "$DEST"/{inventory.sha256,summary.json}
(cd "$DEST" && sha256sum --check --quiet inventory.sha256)
```

Save the exit code before checking the inventory. On a completed panel,
2 means a probe rejection, timeout or invalid report. Without these
failures, 1 denotes a magnitude alarm or an observed branch contradiction
and 3 denotes residual ambiguity. A zero exit clears these diagnostics
only. Read `positive_energy_lost` and `sign` independently. They may
identify real discrepancies smaller than the magnitude alarm. Field 0 is
the half-weighted energy. Fields 1 through 12 are A.xyz to D.xyz. An
absolute discrepancy larger than the binary64 range is recorded as null
with its finite relative error. A failed preflight has a failure record
instead of a complete 31-row summary.

### Observed comparison

**The guarded probe recovered all 14 observable slope errors and the
one nonfinite rejection. Both versions lost nine representable positive
energies.** The fixed panel had 27 local rows, three outside the ideal
slice, one skip and no unresolved references. The 31 request files were
byte-identical between arms. The old probe returned 30 finite reports
and rejected the maximum-share short Rise after parsing, with exit 2
and `nonfinite gradient`. The new probe returned all 31 finite reports.
Each successful report passed the wall, roster, route and internal scan
checks. Of the 31 geometries, 29 were assigned grid requests and two used scan
only. The failed old grid request did not provide a scan comparison.

| Ideal stratum | Observed transition from 1f5e75c to 9af70e2 | Count |
| --- | --- | ---: |
| Local | Lost slope → compatible active | 10 |
| Local | Extra rise → compatible flat | 4 |
| Local | Compatible active → compatible active | 6 |
| Local | Compatible flat → compatible flat | 7 |
| Outside | Rejected → compatible flat | 1 |
| Outside | Compatible active → compatible active | 2 |
| Skip | Zero → zero | 1 |

For example, on the oblique positive perturbation at the middle
tolerance, the kind 0 D.z changed from zero to 0.1837762994804662.
At the next larger tolerance both versions gave zero. The subnormal
tolerance case `tiny-rise` recovered D.z = 0.4244131815783876 even
though its ideal energy itself rounds to zero. The maximum-share
`false-overflow` result is flat as expected. Its share exceeds the
guard limit, so this is evidence about fallback behavior.

All 403 scalars from the guarded probe met the magnitude criterion.
The 372 gradient entries had no sign discrepancies. Of the 403 scalars,
137 differ numerically from correctly rounded real targets. The maximum absolute gradient
difference is 3.725290298461914 × 10⁻⁹ on the unusually large gradient
of `active-small-normal`. The maximum relative gradient difference
over all cases is 3.222 × 10⁻¹⁶. The energy error peaks at
3.511 × 10⁻²⁵ on `short-axis`, outside the ideal slice.

The same nine energy losses persist in both arms. They occur on the
two Drop reflections, plane, active small normal, kind 1 Drop and
the four oblique middle tolerances. The real targets rounded to
binary64 range from 9.11 × 10⁻²⁶ to 2.633 × 10⁻²⁵ kcal/mol. A zero
here is a 100% relative discrepancy. The absolute allowance alone
admits it. The guarded code can choose a nonzero rate while the
rounded local height vanishes. The output confirms this combination,
without observing the intermediate height. This is a remaining limit
on energy accuracy at a kink.

### Receipts

Both probes were supplied builds on Linux x86-64. Each completed build's
launch log and binary manifest identified the same digest as the observed
image and the compiled `enum_probe.verdict`. The recorded source inventories
matched separate Git exports of `physics`, `enum_probe/src` and `dock/src`
at each revision. This checks identities within those inventories. It does
not repeat the toolchain build or certify a real-valued bound in production.
The comparison design at `707e32c` precedes the native panel replay.
The 35 related tests passed on Python 3.12.2. Both private inventories
were checked again after collecting the two arms.

| Artifact | SHA-256 |
| --- | --- |
| Design at 707e32c | `284190ff31cc978fb9dd976b7f4a7d3cd3718bf547c925ba26c9e707244eb4f3` |
| Original probe at 1f5e75c | `9d83db071a123bf1cf13efe6b52005cb4c1b537d6a6e4e09fedc4d07bee15b06` |
| Guarded probe at 9af70e2 | `2146c016628d71e1e486f02333e2616b116a7d2d08acae29f429a3e7ae141271` |
| Original summary | `eff8bb318ae19823841bb9eed7156fde26b5c01ba18a63f35a2d700b116f955e` |
| Guarded summary | `5de0f0fd1b155e517b137a711dc378c64890acf258ca48d935f0f7a28d14a1e0` |
| Original private inventory | `8d0cdc3d429d3973736d466306660120820040e430a8f6c5fecbd6cc3206a9aa` |
| Guarded private inventory | `232d4e485b65742651c76e1a721ce62b76f580cc8fde3a3b820dc0bf7eeaf625` |
