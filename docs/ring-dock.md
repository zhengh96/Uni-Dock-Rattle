# RINGDOCK01 · production alignment replay

Verified Rattle CPU time share is unmeasured. The two official Rattle
programs returned **byte-identical complete responses** for each of
the three [frozen requests](ring-dock-plan.md). On each build enabling
the ring changed all six ring positions compared with each control.
All six calls returned one finite pose with status 0 and empty stderr.

This is an exposed 1G9V development example, using a synthetic ring
target derived from the original input. It compares `141340b8` and
`f0d43fcc`, not the upstream engine. It does not assess pose quality,
rank stability across seeds, speed, or the frequency of ring alignment
in ordinary jobs.

## What changed

The [pipeline](../physics/src/pipeline.rs) always computes the returned
ring column for supplied rings, including under `no`. Only `align` adds
that term to bias and activates it in the Cartesian search. The `no`
mode can also place hydrogens after search. The `empty` control retains
`align` and removes only the ring. There are no point anchors. All three
requests use the same seed, one worker and chain, two search steps, six
local steps and one refinement step. The molecular input and pose
coordinates remain in the controlled archive.

For each returned ring, the [observer](../bench/ring_dock.py) reconstructs
the signed double-area vector A and centroid from the printed coordinates
after binary64 decoding. With d the distance to the rounded target,
it evaluates

\[
-9\frac{(A_x + 2 A_y + 3 A_z)^2}{14(A\cdot A)}
     \frac{1}{1+\exp(3(d-1))}.
\]

| Mode | Bias check | Ring magnitude | Absolute error | Relative error, post hoc |
| --- | --- | ---: | ---: | ---: |
| align | Equal to negative ring score | 10⁻²¹ order | 2.687 × 10⁻³⁵ | 6.966 × 10⁻¹⁵ |
| no | Zero with ring score retained | 10⁻³³ order | 5.068 × 10⁻⁴⁷ | 1.746 × 10⁻¹⁴ |
| empty | Both zero | 0 | — | — |

The small terminal values make the planned absolute threshold of
2⁻³⁶ insensitive to some large relative errors. After observing these
values we tested a synthetic doubled tiny negative energy. It passes
the absolute criterion, even with the same incorrect bias in both
builds. The separate read-only check at `ecd9d525` requires relative
error at most 2⁻³⁶ as well. It rejects the doubled score and accepts
the unchanged archived records. A standalone recomputation from the
same responses using centered Newell normals and 85-digit decimals
agreed to the displayed precision. Decimal agreement does not supply
a rigorous enclosure. The terminal scores cannot identify intermediate
forces or count per-iteration gradient calls.

## Build and capture identities

The historical cis-rate intervention changed two additional physics
sources and was excluded before execution. Both selected builds exited
0. Their dock, gaussian, kernel and physics inventories matched independent
Git exports. Within each build we compared `observed/dock` with
`project/bazel-out/k8-fastbuild/bin/dock/dock.verdict` and checked the
recorded source and binary manifests. The following digests are SHA-256.

| Artifact | Digest |
| --- | --- |
| Plan at `9646bf16` | `84588b99eeb5f8aeb3e0525a80c254c23b9c3f94c5d353bb2b6d610acca276d6` |
| Baseline dock | `8f6aa54cc56b2f6015b460977c9816bdc5fd802ebcee58202daf2b4500c5b776` |
| Candidate dock | `eaa3beb4b1fd8ff29ffefa0c9f8b0b6f8d7138dc939975d4b98bcb16089ac332` |
| Summary from `091430b8` | `b61f29fe41d6416055b6b58be2a50c81c3f5319ba61d385ea35d2844eed5600e` |

| Mode | Request SHA-256 | Complete stdout SHA-256 |
| --- | --- | --- |
| align | `6fb22233832a37c1cda95955ba387873e45124316199b96667cf75b5df63aeea` | `faa13ed9c76a65ff9ee8beec74a0bce89ec82ce3be10c5e815dbba32d19f6457` |
| no | `f0fb75c94741257021265b9210ee7080b53c3be9ccdd0195b7d53088d4b857c4` | `42996ff897fad95dce839a934b559c8917fb7d4b21e1a43de70c60adfd2f8ca8` |
| empty | `67873e0ae6e063bf7c826af798021e0ed9de128bd74eddf56838f27035257b63` | `2e0e94774a822e66fd4ae1314bc4f90183e5ab50e56a4108d87cc0285cdddd73` |

## Controlled replay

Use the archived plain request in `SOURCE`, each build root in
`OLD` and `NEW`, and the independent program digests above in
`OLD_SHA` and `NEW_SHA`. Recheck the original build logs and action
identities separately. A digest comparison alone does not establish
that a particular compiler produced the image.

```sh
python3 -B -m scripts.research skills
python3 -B -m pytest -q tests/test_ring_dock.py tests/test_skill_discovery.py
python3 -B -m bench.ring_dock "$SOURCE" "$OLD" "$OLD_SHA" "$NEW" "$NEW_SHA" "$EXISTING_OUT" \
  --verify b61f29fe41d6416055b6b58be2a50c81c3f5319ba61d385ea35d2844eed5600e
```

The verification command reads the retained image and result bytes
without executing dock. For a separate authorized reproduction use a
fresh private output directory name on an executable filesystem and
omit `--verify`. Preserve every trial directory including failures.
Each contains the request, stdout, stderr and exit status or timeout.

The initial synthetic tests failed on the missing observer. Further
tests exposed malformed build manifest and unmatched directory
acceptance. After the fixes the original run, which also included the private skill-integrity tests, passed 37 tests. The supplemental test
failed on the missing read-only check, then all 38 passed on Linux.
The independent verification used a separate source export and did
not modify the first capture or repeat the search.
