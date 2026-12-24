# From a sign certificate to the polynomial height budget

Verified Rattle CPU time share is unmeasured. This exposed synthetic
development check concerns the Rust host helper in `f9fa287` and
[the real bound](cut-tail.md) at `e4fdd5c`. The proof is unchanged
at integration `09b1a16`. The older `bench/dyad_check.py` check
on the experimental branch traces only through the first sign decision.

## Fixed checks before running

Compile the original `physics/src/angle.rs` and an observed copy from
the same pinned bytes. Only define its point alias in the harness.
Require identical return words for the two copies. At each reached
index independently reconstruct the radix digits with rational
arithmetic and compare to the direct factorial-scaled cosine polynomial
of the binary64 inputs. Check both loops, including their common
index, term, residual, omitted power, factorial, threshold before and
after shifting, and first passing index. Reject missing or extra
events. Require all indices 1 through 8 to appear as initial sign
certificates and as height successes, including successful delays.

Use dyadic tolerances, offsets around tan(1/2), an odd zero residual,
an even zero residual, a subnormal, a local delayed certificate,
and cases that exhaust either loop. Preserve the positive decision
when the height budget fails, including the caller-supplied fallback
word. Exercise the separate refusal of a large inverse-sine argument.
At the scalar height entry set $W=2^{-62}, S=3, τ=2^{-32}$. Then
$12R_1=2^{64}(2τ)^4S$ exactly. The test must reject this index and
pass the next. Check both adjacent W words at fixed S as well.

Try changing the shift, comparison at equality, term update,
factorial, sign polarity, start index and fallback. Keep failures
and surviving variants. Larger angles exercise `resolve` directly,
outside the production near-trans dispatch. An exact scalar tie makes
no claim that a particular four-atom input realizes it. Neither the
rounded height nor the downstream energy is certified by this check.

## Observed path and exact reference

The [probe](../bench/tail_step_probe.rs) records signed radix-$2^{32}$
digits in the sign loop at `angle.rs:172–173` and the height loop at
`angle.rs:103–110` of `f9fa287`. The [reader](../bench/tail_step.py)
forms the Gram products of $u=B-A$, $v=C-B$, $b=D-C$. It computes

$$
x=(u\cdot v)(v\cdot b)-(u\cdot b)|v|^2,\qquad
S=(|u|^2|v|^2-(u\cdot v)^2)(|v|^2|b|^2-(v\cdot b)^2),
\qquad W=S-x^2.
$$

This avoids the host determinant. Each case has $x<0$, $0<W<S$ and
$0<τ<π/2$. The frame corresponds to $δ=\arctan(\sqrt W/|x|)$.
For $z=2τ$, the independent reference uses direct powers and
factorials to evaluate

$$
R_k=(2k)!\left(2W+S\sum_{j=1}^{k}(-1)^j\frac{z^{2j}}{(2j)!}\right).
$$

An odd $R_k≥0$ first establishes a positive sign. An even $R_k≤0$
establishes inactivity. In the active case, the second loop starts
with the same term and residual at that index. Its factorial still
counts all indices from 1. With $q=(2k+1)(2k+2)$ the recorded
unshifted threshold is $qR_k$. Decreasing the radix exponent by two
preserves the digits and represents $qR_k/2^{64}$ exactly. Its
strict comparison with $P_k=S z^{2k+2}$ is the premise of
`CutCosLaw.height_budget` at the **passing** index. The oracle
checks the represented values independently, including the ninth
power term at the cap.

The 264 coordinate inputs reproduced every observed return word from
the original. Counts below exclude the three direct scalar inputs.

| Index | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | None |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| First sign certificate | 163 | 7 | 11 | 13 | 14 | 14 | 15 | 17 | 10 |
| First height budget pass | 38 | 66 | 23 | 12 | 7 | 5 | 3 | 3 | 107 |

There were 118 delayed successes, 156 decoded heights, 51 inactive
results and 10 unresolved signs. In 46 active cases the height loop
exhausted its budget. One more passed the polynomial guard but the
large inverse-sine input was outside the decoder range. All 47
returned the supplied fallback word with unit 1 and active sign.
The supplied sentinel tests forwarding only. The caller at
`torsion.rs:82` supplies a rounded excess instead. When the sign is
unresolved, `resolve` returns `None` and the caller exits this path.
The scalar cases passed at indices 2, 2 and 1 in increasing W order.
Across both sets the reader checked 737 sign and 602 height steps.

## Distinguishing counterexamples

Take $A=(0,1,0)$, $B=0$, $C=(1,0,0)$, $D=(1,-1,3τ/2)$ and
$τ=2^{-21}$. Here $V=1$, $W=(3τ/2)^2$, $R_1=4W-z^2S$ and
$2^{32}P_1<12R_1<2^{64}P_1$. The third lower polynomial $F_3$
already gives $2^{64}(2F_3-R_1)>R_1$ as checked by
[exact fractions](../tests/test_tail_step.py). Thus using a one-limb
shift would violate the desired error bound. The corresponding
changed executable passed at index 1 instead of 2. Its positive
height word was 4508103226997861341, 546 steps below the original
4508103226997861887. This difference compares two implementations.
It does not measure either one's distance from a correctly rounded
transcendental result.

At the direct scalar tie, using a non-strict comparison passed at
index 1 instead of 2. Both returned the same word 4450626506510670050.
The variant violates the exact branch policy. Equality alone would
still permit the non-strict mathematical error conclusion. The other
seven rejected edits reset the first index, reversed the residual
update polarity, changed the factorial, accepted on sign alone,
replaced the omitted term, stopped one step early or cleared the
fallback. All nine compiled and ran. The checker requires the
intended case and diagnostic and retains the raw trace of each edit.

## Reproduce

The single-core Linux run used Python 3.12.2 and rustc 1.99.0-nightly
`d453bdd8f`, with the x86-64 musl target, rust-lld and overflow checks.
The 14 focused tests passed. Use a checkout containing the historical
commit object to extract the helper. These commands keep the generated
files outside the checkout.

```bash
set -euo pipefail
tmp=$(mktemp -d)
git show f9fa287625f1f2db35c4053abe5a759ab62be96b:physics/src/angle.rs > "$tmp/angle.rs"
python3 -B -m pytest -q tests/test_cut_cos_law.py tests/test_cut_tail.py tests/test_tail_step.py
python3 -B -m bench.tail_step "$tmp/angle.rs" "$tmp/results" --mutate
sha256sum "$tmp/results/base/trace" "$tmp/results/report.json"
```

The helper SHA-256 was
`6b185673a5fe7d2fce8766398ec30fbae14a54da367b56ca1a6249bff86eaefb`.
The baseline trace was byte-identical in two runs, SHA-256
`5f7fdebc649232b3601c6f79b2324a9f895ebc7669cdf84c47afa55ffffccc36`.
The final report at `80476f7` had SHA-256
`47919011fa3cf8e49cae8f19966a93d49c6f42f62cc7aa4688dc14da95496177`.
The synthetic records exercise the helper directly. The experiment
does not execute the dispatch, prove all limb operations, recheck
AnTT, compile Rattle or measure any docking workload.
