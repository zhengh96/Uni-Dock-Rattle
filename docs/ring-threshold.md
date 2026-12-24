# RINGTHRESH01 · A rounded length can activate a ring

[Predeclared synthetic controls](ring-threshold-plan.md) at `10ca85ca`
were run through both [native diagnostic entry points](ring-overlap.md).
The physics sources in each were identical to `380a3808`.
All seven RD3 calls to `Search::cartesian` agreed with the seven direct
calls to `Ring::add_gradient` on all 22 output words per call.

| k | Exact area length relative to T | Computed length | Energy |
|---|---|---|---|
| 0, 6 | below | predecessor of T | 0 |
| 12, 18 | below | T | −1.4999999999999993 |
| 24 | above | T | −1.4999999999999993 |
| 30, 36 | above | above T | within 2⁻⁴⁰ of −1.5 |

The stored area threshold T is `0x1.0c6f7a0b5ed8dp-20` in Å².
At k = 18 the exact squared margin is −3744864687348505 · 2⁻¹⁴⁴ Å⁴.
The ordered squared norm is `0x1.19799812dea10p-40`. Its square root
rounds to T. The program applies the ring and returns a maximum absolute
gradient component of 0.16671350420051798. In the exact model the ring
is inactive in an open neighborhood, so its entire field is zero.

All six sites are distinct. The independent rational calculation checks
every centroid and area sum and each edge cross product in the replay.
The predicted length is checked against the exact squared endpoints of
the binary64 rounding cell. The native binaries expose the energy and
field. The intermediate values above come from the source-level replay.

Skipping equality would suppress k = 24 as well. Keep the implemented
strict comparison. Applying the [real derivative](ring-pullback.md)
requires agreement with the real branch. Even zero area-vector error
cannot guarantee agreement without allowing for the norm computation.
Both probes share the gradient implementation. Agreement and nonzero
field checks cannot establish its accuracy. These extremely small hexagons are constructed numerical tests and give
no estimate for ordinary molecular geometry.

## Reproduction

Use the two unchanged RINGOVERLAP01 binaries, matching the hashes in
[the replay](../bench/ring_threshold.py) and the original verdicts. The
second probe takes RD3 with a single isolated ring. Its seventh site is
unreferenced. Both programs use a fixed target normal along z.

```sh
python3 -B -m pytest -q tests/test_ring_threshold.py tests/test_ring_overlap.py
python3 -B -m bench.ring_threshold "$DIRECT" "$CARTESIAN" "$NEW_OUTPUT"
sha256sum "$NEW_OUTPUT/results.json"
```

The recorded summary SHA-256 is
`37c460e803e9170f5f02578743829c06d54b9ce09b78d99cf78dfaa2cd1a83ee`.
The development test separately compiles a changed equality comparison.
The official diagnostics do not include that change. This is a branch
test, with no timing or production CPU attribution.
