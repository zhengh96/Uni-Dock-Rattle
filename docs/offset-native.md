# Native replay of the offset counterexamples

## UDR-OFFSET02 exploratory design

Use the 21 synthetic rows already exposed in the [development differential](offset-review.md)
at `fcd54c1`. The original probe has digest
`c4538b9cff0084bcdde5fb847ca65675fd1318a7e310478f8d570298b51aa0f0`.
The probe supplied for `1f5e75c` has digest
`9d83db071a123bf1cf13efe6b52005cb4c1b537d6a6e4e09fedc4d07bee15b06`.
Require each probe, its corresponding compiled verdict file and the
separately provided digest to agree before use. Preserve the inputs, both
output streams and status even if the process fails. No retries.

The RD3 enumeration probe fixes search weights. Exclude the weight-2 case
explicitly. Reuse the other twenty geometries, tolerances and shares with
the default search weight 1/2. Four bonded carbon sites have no rotors,
and the lone receptor site is too far for any pair. Require an empty exact
interaction list and zero wall terms. Compare all 13 values to the same
independent reference, scaling the raw energy by 1/2 before comparison.
Report changes in sign including zero, separately from discrepancies
beyond the existing strain-panel absolute or relative allowance of 2e−14.

Use a 32 Å grid box for 18 geometries. Require ordered agreement with
the probe's internal exhaustive scan, lookup at all four sites and the
complete row trace. For all twenty geometries also force exhaustive
scanning by widening only the y extent beyond the tick range, keeping
the wall inactive. Compare every returned word between successful routes.
The two very long synthetic normals require a wide box so only a scan is
meaningful there. A probe failure before the internal scan leaves its
equality check unavailable. Preserve the separate scan result. Do not
equate a missing value with a zero or infer which write failed.

The hypotheses are that the native host exhibits the same lost and
spurious slopes as the developer preview and that it rejects the new
nonfinite field at maximum share. A changed sign classification, branch,
or exit contradicts the corresponding prediction. Interpret failures of
the format or identity checks separately. This is a fixed-pose numerical
diagnostic using no molecular dataset. Verified CPU time is unmeasured.

## Native results

The native program reproduces the adverse branches. **Keep the
unrestricted change out of the default path.** Both executable copies
matched their respective verdict bytes and the digests above. All 38
inputs matched byte for byte across arms. Both programs accepted the
RD3 inputs through parsing. The original returned 38 finite fields.
The new program returned 36 finite fields and rejected the same geometry
on both routes. The 18 original and 17 new successful grid runs matched
their independent wide-box scans bit for bit, including signed zero. The
grid runs also passed the probe's same-box internal scan and row checks.

The following counts use one forced scan per geometry. An alarm means
that any of the 13 values fails the magnitude check. Zero and sign changes
are recorded separately in the report. None of the selected cases or
their two routing modes is an independent sample of molecular incidence.

| Original → 1f5e75c | Geometries | Observation |
| --- | ---: | --- |
| Clear → alarm | 8 | Both reflections of Drop and Rise, short Rise, the x plane, the active small normal, kind 1 Rise |
| Clear → execution failure | 1 | Maximum-share short Rise |
| Alarm → clear | 3 | Nonzero side at zero tolerance, subnormal planar and cosine offsets |
| Alarm → alarm | 1 | Kind 1 Drop |
| Clear → clear | 7 | Other controls |

For positive z, the observed D.z in Drop changed from 0.31830988920339726
to zero. In Rise it changed from zero to 0.3183098910906512. Kind 1 Rise
changed from zero to 0.4774648403161225. In the subnormal planar case
the recovered D.z was 2.861117485757028e307. The represented energy and
two small nonzero y components were still lost. The new cosine result
also lost four small nonzero components.

Both new maximum-share short Rise attempts exited 2 and wrote
`nonfinite gradient` to stderr. Their stdout had the expected grid flag
(1 or 0 respectively), heavy roster and empty internal pair list.
The [probe](../enum_probe/src/main.rt) emits these after parsing and
checks the observed and plain results before rejecting a nonfinite
gradient. It emits no component values in this failure mode. The two
failures establish that an independent scan also fails. There is no
native evidence of the specific nonfinite axes or equality of their words.
The old program returned all zeros on both routes, as the oracle requires.

All 494 successful original and 468 successful new numeric returns
agreed with the corresponding Rust preview after weighting its subtotal
by 1/2. This comparison used numeric equality, which equates signed zeros.
It excludes the two nonfinite exits. The comparison exercises the
production Cartesian implementation inside the probe. It does not
exercise DMS conversion, the full docking CLI or the weight-2 example.
Verifying the supplied file identity does not recheck the compiler or
prove the geometric bound.

## Reproduce or test a guarded revision

Use analysis revision `93e4dfc` and the [replay driver](../bench/offset_native.py)
on Linux x86-64 with Python 3.12.2. Run once per image. Supply the digest
from a separate build record and a fresh destination. The roster digest
binds the ordered names, routes and exact RD3 request bytes.

```sh
taskset -c 15 nice -n 18 python3 -B -m pytest -p no:cacheprovider -q \
    tests/test_offset_native.py tests/test_offset_review.py
taskset -c 15 nice -n 18 python3 -B -m bench.offset_native \
    "$PROGRAM" "$VERDICT" "$INDEPENDENT_SHA256" "$DEST" \
    --requests-sha256 c923c0ef306e99e5b93edfb2f39e9277a0e79785d36e2d3ccdf205d122d102a7
```

The driver retains all attempts before returning 2 for a failed probe,
invalid output or route mismatch. A zero exit means execution and
route checks completed. Inspect `rows[name][route]` in `summary.json`
for `status`, `observed`, and the `sign` and `magnitude` index lists.
Index 0 is the weighted energy, followed by xyz for A through D.
An unavailable comparison has `routes_equal` set to null.

| Record | SHA-256 |
| --- | --- |
| Design at de67550 | `9e5563834b1e051d5683aa9f3d500eb9d9f2af28859f61c1265fe16e3a8e8098` |
| Original summary | `313a7840d6f66b248ea9ee9ee01277965ab21dad1c6f370f35eabbda397f2801` |
| 1f5e75c summary | `8506b25e744cb66cca07fa203331973d2498e4a22c8c18f5a6aab7e0423586a8` |
| Private UDR-OFFSET02 inventory | `1e780220c3aea80a2b40f092d5640a3af4855322c56cf41896d598093f44cec9` |
