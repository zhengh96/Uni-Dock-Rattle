# Exact orientation for a signed dihedral

Verified Rattle CPU time share is **unmeasured**. This is a synthetic
diagnostic of an exposed failure in the argument of the signed angle.
The docking caller, periodic fold, endpoint convention and distance
cutoffs are unchanged.

## Interface and intended use

[cutoff::orientation](../physics/src/cutoff.rs) accepts A, B, C and D,
each a three-component point. For the real values of the twelve stored
binary64 words its target, in cubic Å, is

$$
T=((A-B)\times(D-C))\cdot(C-B).
$$

Nonfinite input gives `None`. Exact zero, including coplanar and repeated
points, gives `Some((0, 0.0, 0))`. Otherwise the tuple contains the exact
sign as `i8`, a binary64 significand in [1,2), and an `i32` exponent. The
magnitude is rounded once to 53 significant bits, nearest with ties to
even, with an unrestricted exponent. Its relative rounding error is at
most $2^{-53}$. This represents even $2^{-3222}$ without flushing it to
zero. Forming the product as a single binary64 can lose this property.

In the [existing frame](dihedral-jacobian.md) write $u=B-A$, $v=C-B$,
$w=D-C$, $a=u\times v$, $b=v\times w$. The vector triple product gives
$a\times b=v(a\cdot w)=vT$. On a nondegenerate frame the exact second
coordinate of the point $(x,y)$ used by `atan2(y,x)` is $y=|v|T$.
Its sign is the returned sign. The scaling by $|v|$ is essential away
from a unit central bond.

A future caller can retain the existing degeneracy rule and use this
computation when a bound fails to separate the sign from zero. For
$x=a\cdot b<0$ it should carry the side and the small angular distance
from trans separately. Rounding back to an angle near π and then folding
can erase the side again. Reliable evaluation of x, the ratio, the fold
and the downstream derivative still needs separate work. The orientation
does not distinguish a degenerate frame from other coplanar inputs.

## Integer range and rounding argument

Shewchuk's [original paper, sections 2.1 and 4.2–4.4](https://people.eecs.berkeley.edu/~jrs/papers/robustr.pdf)
describes determinant-sign predicates and adaptive floating expansions.
Here the full exponent range and a magnitude are required. The code
uses the project's fixed-width digit extraction and integer products.
The following is a paper argument, pending machine verification.

1. In units of $2^{-1074}$ each finite input is an integer of magnitude
   below $2^{2098}$. The existing `digits` splits it in radix $B=2^{26}$.
   A normal number contributes its 53-bit significand shifted by the
   biased exponent minus one. Subnormals start at bit zero. The starting
   limb is at most 78. Three signed digits suffice since 53 + 25 = 78.
2. Write $[X,Y,Z]=(X\times Y)\cdot Z$. Multilinearity and repeated-row
   cancellation give $T=[A,D,C]+[B,C,D]+[A,B,D]+[A,C,B]$. There are
   24 scalar triple products, each with at most 27 updates at indices
   0 through 240. The first two factors multiply in `i64` below $2^{52}$
   in magnitude. Widening before the third gives a product below $2^{78}$.
   Every partial coefficient is bounded by $648\,2^{78}<2^{88}$.
3. Let $N=T\,2^{3222}$. Then $|N|<24\,2^{6294}<B^{243}$. For low-to-high
   floor carries $c_{i+1}=\lfloor(c_i+n_i)/B\rfloor$, $c_0=0$,
   $|c_i|\le2^{63}$ follows by induction from the coefficient bound.
   The signed intermediate sum stays below $2^{89}$ in magnitude.
   The final carry equals $\lfloor N/B^{243}\rfloor$, either −1 or 0.
   Repeating with coefficients multiplied by the recovered sign yields
   canonical digits for $|N|$ with zero final carry. No high digit means
   exact zero.
4. Four leading limbs have 79–104 significant bits. Shorter values fit
   in the same `u128` window with no omitted tail. Align the highest bit
   with significand bit 52. The first discarded bit and all lower bits,
   including omitted limbs, decide whether to round up. At an exact
   midpoint round up only for an odd retained integer. A carry to bit
   53 increments the exponent. The integer bit position before rounding
   lies in 0 through 6298, so subtracting 3222 and possibly adding one fits
   easily in `i32`.

The local coefficient array occupies 3,888 bytes. Each call has at most
648 triple-product updates, two 243-limb carry passes and an optional
tail scan. These are work bounds, not measurements of stack or speed.

## Reproduction and controls

The [rational oracle](../tests/test_orientation.py) subtracts coordinates
first and evaluates the cross product in Python fractions. Only the
normalized rational is converted to float. Each line of the [driver](../bench/orientation/src/driver.rs)
consists of twelve decimal u64 bit patterns in point order. A nonfinite
coordinate returns `invalid`. A malformed row exits with code 2.

Run the isolated development preview with Python 3.12, pytest and the
project Rust toolchain. To exercise the [native target](../bench/orientation/BUILD.bazel)
from a clean build, bootstrap Rattle first. Use the digest saved by the
builder of the verified diagnostic for `ORIENTATION_SHA256`.

```bash
python3 -B -m pytest -q tests/test_orientation.py
bazel build --@rules_rust//rust/toolchain/channel=nightly \
  --@rattle//bazel:rattle=@rattle//:bootstrapped //bench/orientation:orientation
export ORIENTATION_PROBE="$PWD/bazel-bin/bench/orientation/orientation"
export ORIENTATION_SHA256
python3 -B -m pytest -q tests/test_orientation.py
```

On Linux the preview and an isolated Rattle executable passed nine tests
each. The six numerical groups contain 10 CUT01 rows, 72 permutations
and translations, 63 extreme and cancellation cases, 10 rounding cases,
2,303 exponent and mixed-scale cases, and 48 nonfinite rows. Three
additional tests reject malformed rows.

* For the CUT01 inputs $A=(0,1+d,s)$, $B=0$, $C=(1,0,0)$,
  $D=(1,-1,s(-1+t))$ with $s=\pm1$, $d=2^{-52}$ and $t=d/2$,
  the direct floating determinant gives zero twice. The prototype
  preserves $s(-2^{-53}+2^{-105})$ with exponent −54.
* With M the largest finite value and h the smallest positive subnormal,
  the rows $(M,M,h),(M,M,0),(0,h,0),(h,2h,0)$ have $T=h^3$. Products of
  order $M^2h$ cancel. All 24 permutations retained the right sign.
* Deleting $[A,C,B]$ passed every CUT01 row because B was zero. It
  failed 183 of the 2,506 numerical rows, including A = (0,1,0),
  B = (1,0,0), C = (1,0,1), D = 0. Ignoring the tail at a midpoint
  failed two rows, including $(1+2^{-53})(1+2^{-1074})$ and its
  sign reversal.

## Build evidence and limits

The measured source was `b7536c7` on `c6fc2a3`. We ran the pinned
compiler's physics Interface and Bodies actions and the diagnostic
Bodies action with the new interface. We did not run the full cold
Bazel command above. For the executable comparison we compiled a copy
of the same `cutoff.rs` as a local module alongside the same driver.
The isolated entry point replaced `pub use physics::cutoff;` with
`pub mod cutoff;` and imported `geometry`, `contact_edges` and
`cavity_edges` from the retained `be7bcb9` library. The unrelated
distance routines were not invoked. The pinned Rattle Bodies, Theorem
and whole-program Verdict actions ran with no fallback for each image.
Both deliberate errors also passed those actions. This Rust-dialect
module has no checked functional contract for orientation.

| Artifact | SHA-256 |
| --- | --- |
| Compiler | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Cutoff source | `9019fc854fce92b3678bf4c088718d8902642d149a0fad25f6700a1f945a3c53` |
| Driver | `a7383a12abe8ff6bb4da4e3684c99cdda7045cdb3051f7164faa10ea1fe1600c` |
| Isolated executable | `fae3e3c5bdc7211bb2c7bc25d92f3130fd978907cab1eaa72efb5946eadf4152` |
| Missing determinant | `295e6393d7b0c26b9302c2ac7117a29ab9e616231edcf5aca1baf573d0549082` |
| Ignored tail | `fc148df953624dba61292be138ebf22bc7215b9b483c7f638bf5dd77b22af70a` |
| 2,506 requests in test order | `edc919fc3d45427dc799115d6f6c92c5602eaa5d3269a6066b46c54ff1cafa51` |
| Native and independent expected output | `f2c76e9d00efe49b9edbc87d7b0b44fbf4873f092c5385b2c31f4d4f8d21123c` |
