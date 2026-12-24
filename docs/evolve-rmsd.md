# RE-002-UDR-01. Single-point clustering regression

## Exposed pilot protocol

This retrospective check starts at Uni-Dock-Rattle
`5d303c40232bdb8d32c9c3e645f51bb8202cd7b6`. The RE-002 handoff
already disclosed the example, expected response and suggested mutation
before this protocol was written. The coordinates also occur in
[`bench/check_surface.py`](../bench/check_surface.py). The transfer to
the RMSD interface tests incremental regression coverage on known data.
The only external inputs are the two static files
`delivery/RE002/strict.request` and `delivery/RE002/strict.expected`
at Rattle-Evolve `f626701`.

The [clustering predicate](proofs.md#rmsd-clustering-before-refinement)
compares the sum of squared distances D in the common receptor frame
against T = nr², with fixed point correspondence and strict acceptance
D < T. Use the exact values of the represented binary64 inputs. For this
single-point case decode the seven words as signed integers on a common
power-of-two grid, independently compute D − T, and check the direction
of the separately rounded decision.

The hypothesis is that the new input exposes an incorrect early acceptance
missed by the existing RMSD probe. The prior probe might already reject
the change on this revision, or the independent calculation might disagree
with the supplied label. Compare exactly two development previews built
with identical flags on the same Linux CPU. In a disposable second source
tree only, replace the unique `below(sum, self.lower)` by
`below(sum, self.threshold)` in `physics/src/rmsd.rs`. Record the old
probe outcome on both binaries. Run the single request through each
binary, keeping both exit codes, stdout and stderr. Require successful
execution with empty stderr and verify the full decision and threshold
word. A crash does not demonstrate the target failure.

Add the case to the existing regression only if the arithmetic and
unmodified preview agree with the supplied response and the isolated
variant exhibits the predicted false acceptance. Require the enhanced
suite to reject that variant while passing the original preview and
retaining all prior assertions. Keep negative findings, distinct request
counts, build identities and costs. Stop after this case without searching
additional radii or changing production behavior.

The development preview does not establish native execution, a formal
proof, performance or docking quality. Verified Rattle CPU time share
is [unmeasured](verified-share.md) for this check.

## Observed result

**Adopt the single regression.** The original implementation returned
the correct answer. The earlier RMSD test set missed the isolated guard
change. This result says nothing about whether another test or a proof
obligation would also detect that change.

The packet represents radius 8 Å and one pair. Scaling the seven input
words by 2¹⁰⁴ gives integers. Squaring the differences and subtracting the
scaled squared radius gives the exact margin in Å²

$$
D-T = 852409627209223418783694626512264483778037022721 / 2^{207}
    \approx 4.144186041499154\times10^{-15}.
$$

The sequential binary64 computation instead gives D − T = −2⁻⁴⁷ Å².
The unmodified lower edge sends this case to the exact predicate. Using
the nominal threshold for early acceptance takes the wrong branch.

| Observation | Original preview | Isolated variant |
| --- | --- | --- |
| Initial probe, 458 distinct requests | 0 disagreements | 0 disagreements |
| Supplied request, complete stdout line | `0 4634204016564240384` | `1 4634204016564240384` |
| Enhanced probe, 459 distinct requests | 0 disagreements | 1 disagreement |
| Enhanced Python checker exit code | 0 | 1 |

Both single requests and both valid full streams exited 0 with empty
stderr. All 458 prior request bytes were retained as a prefix, and the
corresponding responses matched across arms. The new packet was absent
before and occurs once now. The count outside the probe's ambiguity band
remained 262. Disagreements between rounded and exact arithmetic increased
from 53 to 54. The earlier probe and the enhanced original also passed
all seven malformed requests. The enhanced variant stops before these
checks on the intended exact-decision error. The direct Python checks
went from one pass and one missing-case failure to two passes.

## Reproduction

Use a clean Linux x86-64 development host and one available CPU. The trial
used Python 3.12.2, rustc 1.99.0-nightly `d453bdd8f` and GCC 11.2.0 as
the link driver. Run from this checkout. The two static byte strings are
preserved in [the regression test](../tests/test_evolve_rmsd.py).

```bash
set -euo pipefail
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
d=$(mktemp -d)
mkdir "$d"/{original,generated}
git archive 5d303c4 bench/{dev_numeric.rs,check_reduction.py,check_rmsd.py} \
    scripts/dev_dialect.py physics/src/{geometry,rmsd,cutoff}.rs \
    numeric/src/driver.rs {kernel,physics,gaussian}/src/lib.rt | tar -C "$d/original" -xf -
cp -R "$d/original" "$d/altered"
file="$d/altered/physics/src/rmsd.rs"
test "$(grep -Fc 'below(sum, self.lower)' "$file")" = 1
sed -i 's/below(sum, self\.lower)/below(sum, self.threshold)/' "$file"
export UNIDOCK_DEV_DIALECT="$d/generated"
python3 "$d/original/scripts/dev_dialect.py" "$UNIDOCK_DEV_DIALECT"
python3 -m pytest -q tests/test_evolve_rmsd.py
python3 -c 'import pathlib,runpy,sys
t=runpy.run_path("tests/test_evolve_rmsd.py")
for name in ("REQUEST","EXPECTED"):
    (pathlib.Path(sys.argv[1])/name).write_bytes(t[name])' "$d"
probe='import sys,bench.check_rmsd as m; print(m.check(sys.argv[1]))'
for arm in original altered; do
    exe="$d/$arm/dev_numeric"
    (cd "$d/$arm" && rustc --edition=2024 -C opt-level=3 -C overflow-checks=yes \
        bench/dev_numeric.rs -o "$exe")
    (cd "$d/original" && python3 -c "$probe" "$exe")
    "$exe" < "$d/REQUEST" > "$d/$arm.out" 2> "$d/$arm.err"
    test ! -s "$d/$arm.err"
done
cmp "$d/EXPECTED" "$d/original.out"
printf '1 4634204016564240384\n' | cmp - "$d/altered.out"
python3 -c "$probe" "$d/original/dev_numeric"
if python3 -c "$probe" "$d/altered/dev_numeric" 2> "$d/variant.log"; then exit 1; fi
grep -F "exact_disagreements': 1" "$d/variant.log"
```

## Trial record

Plan commit `dcc79fd` preceded local measurements. Regression commit
`27678ea` retains the inputs. The following SHA-256 digests identify
the observed bytes. Recompiling in another environment can change the
executable digests.

| Artifact | SHA-256 |
| --- | --- |
| Request | `64e3b5381ea0c1729af909190e9ef2dfb0d7fc069e3412a71c2eca93dd4fdf9f` |
| Expected and original stdout | `95a72ddb4a1ca32634038cc86466930197e5b992a68ea0e1263a3a006ab434f7` |
| Variant stdout | `52fc34f9c3ba9043e2cba6476a0d4a7c78a4b74ce8a121798dd588d24d1a33f1` |
| Original executable | `fcb2546e0f12659d46e76a3455b5c735ba077cce2a3a49e53b35e66420b454f1` |
| Variant executable | `cdf4dbfb3ec9299a2000537c8f29784c03001a56586408811ec0b6352ac493f8` |
| Original request stream | `d984f7724763ce38b1a4d790a7e530f02f9cbc6acf73c781a5a1dd4c41add518` |
| Enhanced request stream | `54c400ca2adace9998d17cd7da47dcaec02174c6eb93ae72f3410e98a7892aa4` |
| Private trial log inventory | `e0446b9a32c65c3ff8b3e4cf6606786a33e84bf1af68e03b1d0dfdfbd263d36f` |

An initial build could not find `cc`. Its diagnostics were retained and
the isolated path was corrected to include the host's GCC driver. Summed
shell timings on one pinned CPU were 3.465 s elapsed for two successful
builds, 2.875 s for checker runs and rechecks and 1.811 s for the failed
build. Together these commands used 7.880 CPU seconds. This accounting
excludes setup, transfers and independent arithmetic. No engine throughput
comparison was attempted.
