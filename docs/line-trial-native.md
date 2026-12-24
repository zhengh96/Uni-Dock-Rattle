# Local line search on the native workspace

At 8fdfb34f the [diagnostic](../bench/line_trial.rt) calls
`Workspace::minimize` with a scripted one-dimensional evaluator.
It exercises the production BFGS trial loop and Rattle Armijo function.
The evaluator supplies synthetic values, including invalid gradients.
It cannot establish that a molecular objective generates such a sequence.

## Reproduce

Use an isolated 8fdfb34f checkout with the pinned Rattle toolchain.
Replace the enumeration driver only in this disposable source tree,
leaving all physics modules unchanged. Build the ordinary whole-program
enumeration target. With the resulting standalone program in `PROBE`,
run the external checks in an environment with the project test dependencies.

```sh
cp bench/line_trial.rt enum_probe/src/main.rt
bazel --batch --ignore_all_rc_files build --jobs=1 \
  --@rules_rust//rust/toolchain/channel=nightly \
  --@rattle//bazel:rattle=@rattle//:bootstrapped \
  --define=checked=off //enum_probe:enum_probe
export PROBE="$PWD/bazel-bin/enum_probe/enum_probe"
python3 -B - <<'PY'
import os
from pathlib import Path
from tests.test_line_trial import cases, check, test_refuse_unmatched_script

if not __debug__:
    raise RuntimeError("assertions disabled")
exe = Path(os.environ["PROBE"]).resolve(strict=True)
for case in cases():
    check(exe, case)
for invalid in test_refuse_unmatched_script.pytestmark[0].args[1]:
    test_refuse_unmatched_script(exe, invalid)
PY
```

The retained run replayed the compiler actions for the diagnostic
against the five existing physics products at b7f65fc after checking
their hashes and comparing the kernel, Gaussian, physics and enumeration
source trees with the 8fdfb34f export. Both builds used the official
compiler executable with SHA-256
`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`.
This was a dependency reuse test. A clean reproduction may generate
different executable bytes and should independently check the replies.

## Observations

All eight scripts matched the expected visited positions, final
argument, value, norm, accepted count, evaluation count and stopping
reason. At the rounded Armijo boundary the second trial was accepted.
When every trial failed, the initial negative zero was retained after
17 evaluations. Exhaustion following one accepted step kept that step
after 19 evaluations. An initial position of 2⁶⁴ absorbed every trial
displacement and only the initial evaluation was called. Five malformed
or invalid scripts returned status 2 with no result.

The first wrapper exited 1 because its final source check compared the
temporary diagnostic entry with the original enumeration entry. Only
that path differed. The second isolated run saved both entry files,
verified the compiled input against the diagnostic and restored the
temporary tree before the final inventory check. It exited 0. The
executables and all 13 request and response records were byte-identical.

UDR-20261221-LINETRIAL01 retains both runs. Executable SHA-256
`f8af70fe416f1ed3dfcc8c0b2f66c138a546c3a8942fb2b5e9cbbb9e7809e24a`.
Case inventory SHA-256
`d8eab6585499073774469b1b78b348d66dd5f90c293eabb7b770daa65b6f14ba`.
The observations do not certify convergence, Hessian updates, CPU time
share, molecular accuracy or speed.

## Additional equality case

After review, the same native image passed a ninth script and all
thirteen original cases with explicit status 2 and empty stdout for
invalid inputs. The extra initial gradient 2⁻¹⁶ exceeds 10⁻⁵.
At energy 2²⁰ the full-step threshold rounds back to the incumbent.
The solver rejected equality, tried the half step and accepted the
adjacent lower energy. The scalar evaluator is still synthetic.
UDR-20261221-LINETRIAL02 preserves the additional input and output,
with output SHA-256
`46580a51d1331605ae6f178d3b3aef748ff091f286443bda1f2b754c8fed11bc`.
