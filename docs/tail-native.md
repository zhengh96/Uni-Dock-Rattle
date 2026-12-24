# UDR-TAILHOST02 · native energy and field at the Cartesian tail

Verified CPU time share is **unmeasured**. This is an exposed synthetic
test of an existing official Rattle diagnostic. No build or docking run.

## Protocol before observing these cases

Use the [supplemental Search image](ring-overlap.md#supplemental-native-search-run)
only. Require the original diagnostic ELF and verdict, driver and physics
source inventory, compiler and four compiled physics digests. Feed one
ordered batch to the RD3 parser and Search::cartesian. The host formulas
come from physics at f0d43fcc. This is older than the torsion correction
in the [development experiment](tail-host.md) at a2f06ddd.

Keep the same planar six sites, two active upper y walls and heavy anchor
at unit distance. For the fixed Alignment scale 1/2 double the anchor
strength to 2/3. The walls and anchor give 10 + 5 and the anchor's z
derivative at site 0 is −7.5. For ring scale 3, slope 2 and midpoint 3,
put the target at +3 on a chosen axis. Unit vertical normal alignment
gives energy −3s/4 at strength s. Use 20 for −15 and 2⁻⁴⁸/3 for
−2⁻⁵⁰. These energies match the earlier experiment at the center point.
The slope differs. In this image a parallel ring adds its energy divided
by six to each coordinate on the chosen axis, with zero tilt.

Check all center energy and field words, including zeros, in this order.

1. Anchor alone, then an orthogonal ring. Their outputs must coincide.
2. Tiny ring only. Energy stays 15. Its z derivative survives at five sites.
3. Tiny, orthogonal, large and the reverse. Include the old planar kind-1
   share 2 at zero angle. At weight 1/2 the strain adds one with zero
   derivative. Expect energies 1 and 1 − 2⁻⁵⁰ and identical fields.
4. One large ring with target on x, y or z. The three energies must be
   zero with distinct fields. Include wall and anchor terms throughout.
5. Retain the z ring, add point 6 at (1,0,s) with s = ±1, and use
   kind 2 on sites (1,0,3,6), share 2. Expect angle sπ/2, ideal weighted
   energy 1/2 and returned word one step below 1/2 under ordinary
   binary64 atan2 and cosine. Require y increments +1/2 and −1/2 at
   sites 3 and 6, z increments −s/2 and +s/2 at sites 1 and 0.

Also translate all sites along the chosen axis in each single-large
control. In both mirror cases perturb site 1 z and site 6 y separately.
Compare the seven central energy differences at step 2⁻¹⁶ Å with the
corresponding returned derivatives. Fix absolute tolerance 2⁻²⁵
kcal/mol/Å for these smooth cases. Check finite full-width output on
every offset. Refuse missing rows, diagnostics, a changed program or
incorrect center words. Challenge the reader by exchanging equal-energy
fields, changing one gradient word or breaking the difference pair.
Keep every attempt and stop on unexplained differences.

## Observations

Two fresh processes using the same ELF returned byte-identical results
for 24 RD3 lines. **All 196 center words agreed**, covering ten energies
and 186 Cartesian components. The other 290 words at offset points met
width and finiteness checks. Only their energies entered the difference
test. The largest absolute directional error was 2.445 × 10⁻⁹ kcal/mol/Å
rounded upward.

| Motion | Native gradient projection | Energy difference quotient |
|---|---:|---:|
| Whole ligand x | −15 | −14.999999998894 |
| Whole ligand y | 5 | 5.000000001106 |
| Whole ligand z | −22.5 | −22.499999997555 |
| Site 1 z, positive mirror | −3 | −2.999999999824 |
| Site 6 y, positive mirror | −0.5 | −0.499999999940 |
| Site 1 z, negative mirror | −2 | −1.999999999942 |
| Site 6 y, negative mirror | −0.5 | −0.499999999940 |

At the midpoint the negative energy has radial derivative −E. The
centroid-to-target offset points along the negative axis. Thus the six
equal contributions sum to −15 on the chosen axis, combined with +20
on y from the walls and −7.5 on z from the anchor. In the mirrored
examples let A, B, C, D denote sites 1, 0, 3, 6. The central axis is +x.
Both outer arms are perpendicular to it, so to first order their
azimuth difference changes by −d(Az−Bz) − s d(Dy−Cy). Multiplying by
the weighted energy slope s/2 gives the four specified increments.
The energy 0.49999999999999994 is consistent with evaluating cosine
at the represented right angle. This is a recorded word check. There is
no general error theorem for the trigonometric library here.

The two ring orders returned 1 and 0.9999999999999991. The orthogonal
ring was indistinguishable from no ring in every output word. The tiny
ring kept energy 15 while changing five z derivatives. Hence terminal
output cannot establish every call. Only the earlier development
observer checked zero events. Post-run tests flipped the low bit of
each center word separately and exchanged each pair of offset rows.
The reader rejected 196/196 and 7/7 respectively. These are output
faults, without recompiling the executable.

## Replay

Run in a clean export on the authorized Linux worker. Set `RING_EXPORT`
to the original supplemental job root containing `exit`, `build` and
`observed` with its existing dependencies. The capture directory must
be absent. Python 3.12.2 and the standard library suffice for capture.

```sh
python3 -B -m pytest -q tests/test_tail_native.py
python3 -B -S -m bench.tail_native "$RING_EXPORT" capture
python3 -B -S -m bench.tail_native "$RING_EXPORT" repeat
diff -qr capture repeat
```

The [reader](../bench/tail_native.py) pins both inventory digests and
their contents, the compiler and the physics artifacts. The original
job exited successfully. The parser and objective match a2f06ddd byte
for byte. The physics library and torsion module differ. This run
executes the earlier signed-angle logic and cannot test the later peak
correction. There are no receptor contacts or internal pairs. The
driver fixes Alignment, the ring parameters and positive strain weight.
It cannot test disabled bias, Gaussian bias, the zero-weight guard, the
custom fusion witness, intermediate words, a local optimizer or Monte
Carlo search. It adds native output evidence for the stated geometries
only. No proof, CPU share, docking accuracy or speed claim follows.

The analysis plan and counterexamples were committed at `1b1b7f65`.
The missing-module test failure was retained. Nine tests passed at
`90a6965d`, the same clean export that collected the original and
repeat streams. The diagnostic uses the driver from the supplemental
job at `0df10fcd` with the `f0d43fcc` physics dependency.

| Record | SHA-256 |
|---|---|
| Plan at 1b1b7f65 | `952514aa9b79a8a2c12d52c5d2b147fa27147de12d5a6b033f51765269002bcd` |
| Diagnostic ELF and verdict | `d0f2f41679948ec01efdef88f7de8c95022027f1cb811e28830da611e45ace6d` |
| Driver | `49baf1f6674ab3b386fe6a86000ad333a123c55ddb400e21eec696a29bb3b859` |
| Request | `094f90d39bcd39160562abde09949bfbe2e7f03fa00e6ef069e521474d842495` |
| Stdout | `4d0f5ebd6d93bf606b4ffd21035363b49a9f5528e8411bc31844507afe035217` |
