# BFGSSTEP01 · observed scalar second steps

Verified Rattle CPU time share is unmeasured. The retained native line
probe matched all 18 visited coordinates and all five complete replies
in the [frozen development panel](bfgs-step-plan.md). In one case the
last coordinate distinguishes the full BFGS update from initial scaling
alone, even though both would give the same scalar step in exact arithmetic.

## What ran

The [driver](../bench/line_trial.rt) invokes
[Workspace::minimize](../physics/src/minimize.rs) with a scripted
one-dimensional evaluator, no step bound, zero tolerance and a two-step
limit. The host calls the production Rattle Armijo and matrix entry
functions. Each script supplies the exact binary64 value and derivative
of the prescribed quadratic at **every** expected visit, including
rejected trials. The driver reads replies in order. Agreement with the
quadratic therefore requires checking the coordinate of each visit.

The [original native diagnostic](line-trial-native.md) used the official
compiler at `8fdfb34f` and reused checked products from `b7f65fc`. The
first wrapper's source check failed. The corrected run exited 0 with the
same executable bytes. The kernel, Gaussian, physics, enumeration and
diagnostic source paths below are unchanged at our base `55969cb6`.
This replay used that retained program without rebuilding it.

## Results

All five runs accepted two steps, exited 0 and produced empty stderr.
The visit count includes the initial evaluation. The third case rejected
one first-line trial and the fifth rejected two.

| Case | Visits | Final x | Final energy | Gradient norm | Stop |
| --- | ---: | ---: | ---: | ---: | --- |
| half | 3 | 0 | 0 | 0 | gradient |
| shifted | 3 | 2 | 0 | 0 | gradient |
| third | 4 | 0 | 0 | 0 | gradient |
| fifth | 5 | 2⁻⁵³ | 5 × 2⁻¹⁰⁷ | 5 × 2⁻⁵³ | iterations |
| negative | 3 | 9/2 | −81/16 | 9/4 | iterations |

For the fifth quadratic, the first accepted point is −1/4, with
displacement s = −5/4 and gradient change y = −25/4. The exact inverse
secant s/y = 1/5 would land at zero. The [observer](../bench/bfgs_step.py)
rounds each arithmetic operation to binary64 and returns to rationals
between operations. It predicts a scaled inverse of RN(1/5) and then an
updated entry of approximately 0.20000000000000007. Multiplying the latter
by −5/4 and subtracting from −1/4 gives 2⁻⁵³. This explains a stop at the
iteration limit with nonzero norm. It does not diagnose a solver defect.

## Which changes are visible

The [tests](../tests/test_bfgs_step.py) also compiled the unaltered development
solver and three disposable Rust variants. The table gives the first trial
of the second iteration. Each variant matched the native visits up to that
trial. We interpret no subsequent objective values after a changed coordinate.

| Case | Native and intact development | Skip scaling and update | Skip scaling only | Keep scaling only |
| --- | ---: | ---: | ---: | ---: |
| half | 0 | 1 | 0 | 0 |
| shifted | 2 | −1/4 | 2 | 2 |
| third | 0 | 1 | −2⁻⁵¹ | 0 |
| fifth | 2⁻⁵³ | 1 | 2⁻⁵² | 0 |
| negative | 9/2 | 9/2 | 9/2 | 9/2 |

The changes were visible in four, two and one cases respectively. Negative
curvature bypasses the update. All interventions agree there. These are
development controls only. Native output exposes the visits and return
values, with no direct observation of the internal matrix or its writes.
This numerical check leaves the [LineLedger](line-ledger.md) theorem's
scope unchanged. It does not test the curvature threshold closely,
multidimensional projection, convergence, molecular accuracy or speed.

## Reproduce and check

Use a fresh output path on an executable filesystem and the retained Linux
program as a regular file in `PROBE`. Capture checks the image SHA-256
`f8af70fe416f1ed3dfcc8c0b2f66c138a546c3a8942fb2b5e9cbbb9e7809e24a`
and runs a private copy. Independently built executables may differ.
The source comparison requires both commits locally.

```sh
git diff --exit-code 8fdfb34f 55969cb6 -- kernel gaussian physics enum_probe bench/line_trial.rt
python3 -B -m bench.bfgs_step capture "$PROBE" "$OUT"
python3 -B -m bench.bfgs_step verify "$OUT" ea256517f020d3717f004cf757145f9ae9a15cd43a1f76443360d12ffcd97344
python3 -B -m scripts.research skills
python3 -B -m pytest -q -p no:cacheprovider tests/test_bfgs_step.py tests/test_line_trial.py tests/test_line_ledger.py tests/test_skill_discovery.py
```

Capture retains each request, stdout, stderr and exit status. It emits a
receipt only after the full comparison. Verification checks the external
digest, exact file inventory and reconstructed words. A matching receipt
alone cannot establish that a fresh run took place or authenticate a build.
The fifth stdout SHA-256 was
`9e521710ca9278d7e775bfe72df69c387b648e72feb409e89d3b18cdf2807877`.

The plan and tests at `a16cca31` failed all 12 focused checks before the
observer existed. At `81056414`, all 12 passed with Python 3.12.2 and
Rust 1.99.0-nightly (d453bdd8f). A separate first run of adjacent checks
had 55 passes and three failures because the isolated export omitted
`physics/specs/Lib.antt` and `roundoff/src/Lib.antt`. Including both
unmodified files gave 70 passes across the four original suites, one of
them the private skill-integrity tests.
