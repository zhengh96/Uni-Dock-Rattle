# UDR-CARRY26 · Signed carry on ambiguous contact distances

Freeze the arithmetic goal before changing the implementation. This is
an exposed engineering experiment on the exact fallback in
`physics/src/cutoff.rs` at `38ab8f6f`. There is no new molecular panel.

For **any** signed 64-bit integers c and x, the native step must return
the mathematical floor of (c+x)/67108864 in signed 64 bits. There is
no promise that the input sum fits a signed 64-bit register. Use the
result in the contact and inner-shell sign loop, starting from zero,
in increasing order over all 161 coefficients. Require the same sign
as the unbounded signed polynomial, including exact equality. Masked
RMSD and volume use wider input ranges and are outside this change.

Check a signed cross product of extrema, zeros and adjacent radix
values against independent Euclidean division. Include cancellation
leaving +1, 0 and −1 in the lowest digit with nonzero higher digits.
Test the real executable path for distance cases and replay previously
exposed coefficient vectors where feasible. Reject division truncated
toward zero on −1. Require a direct failure at the contracted result for
a wrong radix. Compilation errors, wrong diagnostic targets or timeouts
are inconclusive. Retain all trials. Report the executed compiler stages,
evidence of caller linkage and any remaining loop or memory assumptions.
No performance, quality, new CPU attribution or publication claim.

## Results for the contact library

At `ddbe1cf3` the real caller in `cutoff::negative` passes the complete
array to [negative_bins](../kernel/src/lib.rt). Both `strict` and
`inner_strict` use it. Each addition widens both signed operands to
128 bits before the arithmetic right shift. The sum ranges from −2⁶⁴
to 2⁶⁴−2, so the shifted result fits in 64 signed bits. Using truncated
division would already fail for a sum of −1.

For any prefix, evaluating the remaining digits with the current carry
must give the same integer as evaluating the original list with zero.
The [invariant](../kernel/proofs/Invariants.antt) imposes this equality
on the iterator suffix. The [sign proof](carry-sign-bridge.md) relates
the postcondition to the strict sign of the unbounded polynomial. The
8 Å statement assumes the coordinate and displacement premises and the
specified branch and sign observations. A 3.5 Å caller shares the loop.
That reuse alone does not discharge its separate geometric obligations.

The pinned Rattle executable (SHA-256
`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`)
checked bodies, interface, contracts, theorem and typing in separate
contact compiler actions using previously built core dependencies.
The positive theorem digest was
`18d894747b57a393e0fff6b2b5921831a3ded015bcbdc7e8b3ea2130ae751e3f`.
The controlled record `UDR-CARRY26-LOOP-A` retains the original and
modified sources, exact commands, diagnostics and exit codes.

For an independent check, use the pinned bootstrap and offline toolchain
in the [build guide](../README.md). Run each change in a fresh checkout
using the same library target. Inspect the named goal and diagnostic.
An unsuccessful command alone is insufficient evidence.

```sh
bazel --batch --ignore_all_rc_files build --jobs=1 \
  --@rules_rust//rust/toolchain/channel=nightly --define=checked=off \
  --@rattle//bazel:rattle=@rattle//:bootstrapped //kernel:contact
```

| Change in the library | Direct rejection in the compiler replay |
| --- | --- |
| Shift by 25 | carry26, returns-clause-quotient |
| Divide the widened sum by 67108864 with truncation | carry26, returns-clause-quotient |
| Pass zero in place of the incoming carry | negative_bins, loop-bin-preserved |
| Return carry ≤ 0 | negative_bins, returns-clause-sign |

Development execution used the same two function bodies extracted by
`scripts.dev_dialect`. All 127 derivative-suite tests passed, including
169 signed operand pairs, 960 cancellation cases and variable-length
checks. The independent integer reader in `bench/check_bins.py` verified
6,146 rows spanning all 2,047 finite exponent fields. These are development
executions. A fresh full-program verdict, native numerical readback and
runtime evidence for the host connection remain separate requirements.
