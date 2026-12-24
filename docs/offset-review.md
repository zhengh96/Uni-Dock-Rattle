# Independent stress review of UDR-OFFSET01

This is a synthetic adversarial check of `1f5e75c` against `9b2350f`.
The public development cases and implementation are known. Reuse neither
the old CUT01 requests nor molecular inputs. Compare the two host strain
functions on the same finite binary64 words. Use the Rust development
dialect to exercise scalar bodies. Verified CPU time is unmeasured.

For A = (0,a,0), B = (0,0,0), C = (l,0,0), D = (l,−h,z), take a,h,l > 0.
The exact local angle is δ = atan(|z|/h). For each piecewise profile
the open side requires δ > τ. The real D.z derivative on that side is
sign(z) times weight × share × h / ((h²+z²)(H−τ)). H is π/2 or π/3.
Use alternating rational bounds on atan to classify the side independently.
Require the selected zero at exact coplanarity and on the flat region.
Compare signs separately from magnitudes. A new lost slope, spurious
slope or nonfinite write with a finite target falsifies unconditional
improvement. Challenge a tolerance rounded onto the local angle, extreme
shares, the output of the subnormal branch, the switch neighborhood and
the normal-length skip. Preserve failures. Cases selected by searching
for branch changes are exploratory. No inference about incidence, docking,
throughput or a compiled Rattle release follows from this test.

## Findings at 1f5e75c

**Block an unrestricted switch.** The local offset repairs a zero-tolerance
failure. At positive tolerances it can both activate a flat penalty and
remove an active one on ordinary length scales. With extreme but finite
parameters, some newly active writes overflow even when the entire real
gradient is representable. These are adverse numerical cases selected
after inspecting the formulas. Their frequency in molecular inputs is
unknown.

### Two unit-share examples

Set l = 1, weight = 1/2, share = 1 and kind = 0. Given the four points
above, x = −ah, the signed determinant is az and the exact local ratio
is |z|/h. All tolerances below are in radians after input conversion.
Both can be produced by the DMS degree conversion in `ud2/dms.py`.

| Case | a | h | z | τ | DMS tolerance (degrees) |
| --- | ---: | ---: | --- | --- | ---: |
| Drop | 1 | 1 | 2⁻²⁶ | next binary64 below z | 8.537736462515938e−7 |
| Rise | 1.25 | 1 | next binary64 above τ | 1.625 × 2⁻²⁶ | 1.38738217515884e−6 |

Write t = |z|/h. For these cases
`t − t³/3 < δ < t − t³/3 + t⁵/5` suffices to decide both branches.
For Drop the lower bound exceeds τ by over 5.51 × 10⁻²⁵. The local
atan rounds to τ, so `cut_ramp` suppresses a true slope. For Rise the
upper bound is below τ by over 1.42 × 10⁻²⁴. The rounded normalized
determinant divided by 1.25 overestimates the ratio. The computed offset
is above τ. The exact determinant **sign** remains correct in both cases.
See `physics/src/torsion.rs` lines 54–77 and `physics/src/lib.rt`
lines 444–457. The Rattle contract specifies the result on these
represented arguments. The counterexamples concern their relation to
the real geometry.

| Profile and control | Reference weighted D.z | Old | New |
| --- | ---: | ---: | ---: |
| Drop | 0.3183098892033972 | 0.31830988920339726 | 0 |
| Rise | 0 | 0 | 0.3183098910906512 |
| Rise with kind 1 | 0 | 0 | 0.4774648403161225 |
| Rise with h and z divided by four | 0 | 0 | 1.2732395643626049 |
| Drop with kind 1 | 0.4774648360698008 | 0 | 0 |
| z = 2⁻⁵⁴, a = h = 1, τ = 0 | 0.3183098861837907 | 0 | 0.3183098861837907 |

Reflecting z gives the opposite signed errors for Drop and Rise. In
the first two rows the new unweighted energy errors are below 3 × 10⁻²⁴.
An energy-only tolerance check misses the gradient changes.

### Switches and extreme scales

* At Drop, changing a from the binary64 predecessor of 1/8 to 1/8
  crosses the x = −1/8 guard. The reference D.z is unchanged. The new
  D.z jumps from 0.31830988920339726 to zero. The same loss occurs when
  l reaches 1 from its immediate predecessor. At the separate |y/x|
  switch, z = 2⁻²⁰ versus its successor with a = h = l = 1, τ = 0,
  the unweighted energy step is about 1.84 × 10⁻¹⁹. No sign reversal
  was observed there.
* For a = 2⁻²⁶, h = 2²⁴ and z = 1/4, Drop's ratio is unchanged.
  The first normal passes the squared-length guard and the new A.z
  vanishes instead of about 2.13614 × 10⁷. Halving a and doubling h
  and z triggers the common skip. These coordinates deliberately exceed
  ordinary bond scales. In particular the x guard alone cannot bound
  either normal away from the small-length threshold.
* Set share to the maximum finite binary64 number in the short Rise
  case above. At the default search weight 1/2 the old and true fields
  are zero. The new subtotal is about 3.79 × 10²⁸⁴ and C.z and D.z
  become infinite. The allowed ranges in `physics/src/input.rs` lines
  118–129 include these finite parameters.
* Independently set a = h = 2, l = 1, z = 2⁻⁵⁴, τ = 0, kind = 0,
  share maximal and search weight 2. All real components have magnitude
  at most about 1.14445 × 10³⁰⁸. The old loop loses the slope. The new
  slope makes `weight * rate` overflow before multiplication by each
  Jacobian entry in `strain_write` (`physics/src/lib.rt` lines 505–509).
  All twelve outputs are nonfinite, including products with zero.
* With a = h = 2, z = 2⁻¹⁰⁷⁴, τ = 0 and share maximal, both versions
  round the raw planar energy to zero despite a representable target
  of about 2.82716 × 10⁻¹⁶. At weight 1/2 the new planar D.z recovers
  the correct 2.86112 × 10³⁰⁷. For the cosine profile the new D.z is
  zero instead of about −5.55 × 10⁻¹⁷, an improvement over the old
  −2.75 × 10²⁹¹. Underflow remains relevant before multiplication.

For a narrow regression-safe trial retain the existing fold for positive
piecewise tolerances until a bound on δ justifies the branch, with a
higher precision fallback for overlap. This preserves existing errors
there, including kind 1 Drop. A fixed angular epsilon changes the intended
potential. Check finite scale factors separately even at zero tolerance.
An overflow-safe path needs to scale the whole product, including each
Jacobian entry, and preserve zero axes. Review accumulation separately.

## Reproduction

The archived run used the driver at `97d0b02` in an experimental
checkout with the new loop at `1f5e75c`. To repeat it, copy the
unchanged driver into a disposable source export of that experimental
version. A main checkout alone lacks the required treatment. The
[driver](../bench/offset_review.py) checks both loop blob IDs. It shares
the geometry and cutoff code and the development preview of the scalar
functions. The only added scalar function between the two versions is
`cut_ramp`. Capture the raw subtotal and twelve weighted components for
each arm. The independent piecewise reference uses rational intervals for
atan and Machin's identity for π. It requires both endpoints to round to
the same reference word. The cosine control uses 80-decimal-digit arithmetic.

```sh
set -euo pipefail
mkdir "$PRIVATE"
git show 9b2350f:physics/src/torsion.rs >"$PRIVATE/old.rs"
taskset -c 15 nice -n 18 python3 -B -m pytest -p no:cacheprovider -q tests/test_offset_review.py
mkdir "$PRIVATE/study"
git archive 1f5e75c | tar -xC "$PRIVATE/study"
cp bench/offset_review.py "$PRIVATE/study/bench/"
(cd "$PRIVATE/study" && taskset -c 15 nice -n 18 python3 -B -m bench.offset_review "$PRIVATE/old.rs" "$PRIVATE/panel")
sha256sum "$PRIVATE/panel"/{input,stdout,report.json}
```

Linux x86-64, Python 3.12.2, rustc 1.99.0-nightly (d453bdd8f).
Five independent synthetic checks passed. The 21 paired cases include
the adverse outcomes above. The observer writes nonfinite values as strings.

| Artifact | SHA-256 |
| --- | --- |
| Input | `3c34dbb49271d7f0b1a852c24c3129fc3758ccbadd893ac913c88bb0fb84efd8` |
| Raw paired output | `e3b2abd603b9b8ef1825f6a8ed47c9361b510d0493ac79572e38534774b96878` |
| Report | `002ae8c6405017000c1ac6c6234e4fbfec88726ca3f6ca69e2582983ae29ca17` |
