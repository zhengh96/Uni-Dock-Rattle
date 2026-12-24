# UDR-CARRYPROBE01 · Signed carry and two strict distance boundaries

Verified CPU share is **unmeasured**. This is a fixed, non-blind diagnostic
under UDR-R1, R1 and R6. Freeze the generator and acceptance tests before
examining a new development or Rattle result. The candidate numerical
driver and callers are from `ddbe1cf3`. Prior exploratory evidence includes
the existing bins, surface and cavity panels and the two points in
`CartesianTraversal.carry_boundary`. No biological data or docking run is
needed.

## Design

The alternative under test is that a shortcut or an incorrect carry returns
the rounded decision for distances that straddle the exact sphere. The
existing panels check individual operations separately. Send the same
coordinate words through five commands in one invocation per executable.
Use `norm` to check the ordered rounded calculation, `band` on that
predicted word for the outer edge flags, `bins` for the sign and every
coefficient, `surface` for the actual 8 Å predicate, and `shell` for the
combined score. There is no `inside` command. The diagnostic covers visible
results. Independent calls cannot reveal which nested branches the executable
took or the bins supplied to its 3.5 Å comparison.

Use exact integer units of 2⁻¹⁰⁷⁴ Å for coordinates. Compare the sum of
squared integer differences with 64 × 2²¹⁴⁸ and 49 × 2²¹⁴⁶. Equality at
8 Å returns outside and score 0. Equality at 3.5 Å returns inside and
score 1. Below 3.5 Å the score is −11. Require exact comparisons with
no slack and check the radius and gap words separately.

Exercise both signs of the smallest subnormal on every axis, ties,
reversed operands, signed zero, cancelling translations, simultaneous
nonzero displacements on all axes and fast decisions. Include existing
surface and cavity anchors. In particular take t = 2⁻¹⁰⁷⁴ and compare
(8,0,0) with (t,2⁻⁵³⁵,t). The exact squared residual is +2t² after
cancelling the linear term. Replacing both transverse components by
2⁻⁵³⁶ gives −8t+t². Both round to 64. At 3.5 Å perturb the exact
(3,1.5,1) displacement with t on one axis. The inner result changes while
the outer bit stays fixed.

Reject the whole panel on any wrong byte-level request, missing, extra or
malformed reply, wrong comparison, coefficient, result word, altered
receipt or process failure. Keep raw requests, replies, diagnostics and
status in a fresh directory. Challenge the checker with independent
alterations including a compensated coefficient change, a lost sign,
a rounded decision, a wrong inner decision and a transport failure.
No retry can replace an earlier failed record.

## Replay and inspection

From a checkout containing this checker use an independently authenticated
SHA-256 for the executable. Linux opens the binary once, hashes it and
executes that descriptor via `/proc/self/fd`. Supply a new directory under
an existing parent. Retain the printed receipt digest outside that directory.

```sh
python3 -B -m bench.carry_native_check run "$PROBE" "$OUT" --sha256 "$PROBE_SHA"
python3 -B -m bench.carry_native_check replay "$OUT" --sha256 "$PROBE_SHA" --receipt "$SEAL"
python3 -B -m pytest -q tests/test_carry_native_check.py tests/test_bins.py tests/test_skill_discovery.py
```

The four members are `request`, `stdout`, `stderr` and `receipt.json`.
The archive holds one request and reply per line in the order above.
The first reply for zero-based case i is line 5i+1. `band` receives the
independently predicted binary64 squared distance, which must match the
`norm` word exactly. `surface` appends two radii of 2 Å. The checker
reuses the exact coefficient, radius and surface checks and computes the
3.5 Å prediction by adding (64−49/4) × 2²¹⁴⁸ to the outer polynomial.
This changes only coefficient 82 by 2²²−49 × 2¹⁴ before carry propagation.
It checks the predicted sign against the independent integer reference,
then checks the visible shell score.

Replay regenerates the panel, checks the exact file set and the detached
receipt digest, requires successful exit and empty diagnostics, then
rechecks every reply. It never executes the program. The digest does
not authenticate the compiler, prove that the process ran or detect
exchanging byte-identical replies. Keep the original build and command
records separately. The original probes are unchanged.

## Development result

Using the `ddbe1cf3` source exports for kernel, Gaussian, physics, numeric
and `bench/dev_numeric.rs`, generate the development preview with the
following commands. The checker is based on `de3178ed`. The two revisions
have the same numeric protocol.

```sh
export UNIDOCK_DEV_DIALECT="$FRESH_BUILD_DIR"
python3 -B scripts/dev_dialect.py "$UNIDOCK_DEV_DIALECT"
rustc --edition=2024 -C opt-level=1 -C overflow-checks=yes -C codegen-units=1 \
    bench/dev_numeric.rs -o "$UNIDOCK_DEV_DIALECT/dev_numeric"
```

A single Linux CPU ran one Rust development invocation with 60 coordinate
pairs. All 300 replies passed. The raw replay agreed. These are counts
on a deliberately adversarial panel. The last column compares a simple
rounded squared-distance test with the exact strict test.

| Sphere | Below | Equal | Above | Rounded-only disagreements |
| --- | ---: | ---: | ---: | ---: |
| 8 Å | 43 | 6 | 11 | 10 |
| 3.5 Å | 12 | 8 | 40 | 8 |

| Development artifact | SHA-256 |
| --- | --- |
| Rust preview | `3ff2b0a3eacf554e3dfa9f8de802bf24468692db9f42b10c223cb14f07d5af8c` |
| Input | `e5d75b32f4c497f89279a185fd1f56a3fe7180d9c246ab5ec7b411e5bbd5f240` |
| Replies | `4856a7cd7ea44db6b38779479eb9f9725908d66ff3d492eb169a0bb9f4534e18` |
| Receipt | `9528a4c56a34e3acd96f0ceca7e579750dff30275cbf8f379fdc7edd6979558e` |

Seven altered copies of the observed replies were each given a new
matching receipt and each failed replay. Case 52 caught an incorrect
outer exclusion shared by both host commands, a changed sign bit, a
compensated pair of bins and a changed band flag. Case 56 caught an
incorrect inner score. Swapping these two groups or dropping the last
line also failed. The initial Linux test could not import the missing
checker. The original final focused suite, which also included the private skill-integrity tests, passed 44 tests, including synthetic
timeout and failed-process controls.

## Native Rattle regression · UDR-CARRY26-REAL-A

On 2026-12-21 UTC the formal build of `ddbe1cf3` returned the same
300 reply lines as the development check above. The independent integer
oracle accepted every answer, including the 10 outer and 8 inner cases
where using only the rounded square would give the wrong branch.
The separate coefficient test passed 6,146 rows over all 2,047 finite
binary64 exponent fields. NaN and both infinities exited with status
2 and empty standard output. These tests concern the stored coordinates.

The ordinary dock program processed three historical PROFILE-ROTOR
block 1 requests on one Linux CPU, without an observer. Seed 1234567,
one worker and the original request budgets were unchanged. Each complete
response matched the historical native program byte for byte.

| System | Poses | SHA-256 of both replies |
|---|---:|---|
| 1G9V | 10 | `f97efcbd007dab36ebed0fb0e4a82b017d14bb798882b546614dbbd2122884d7` |
| 1S19 | 4 | `e5ab44c4a1c9fce9ad592d4b4f0ad861ebadb7a3d0a4d9f768b1946c470eb1d4` |
| 2BSM | 10 | `85aaff01aed910a9b5585bdf03eca443dab9f8bf2f69570ae006059336fe86a8` |

The new Rattle loop specifies the sign of the polynomial supplied to
`negative_bins`. Both strict comparison paths in `physics/src/cutoff.rs`
call it through `negative`. For this build the contact theorem matched
the isolated library trial. The host still constructs the coefficients
and selects the fast or fallback branch. Equality of the three docking
outputs cannot establish whether the fallback executed on any molecule.
Neither the binary mapping nor verified CPU share has been measured
for this build. No quality, timing or release qualification follows.

### Reproduction

Use the [pinned toolchain](../README.md) and a fresh build root at
`ddbe1cf3c75736c3d9ef7099064a7e78722a2466`. Keep the execution log
outside the source tree. The audited build also used a private offline
dependency cache. The command below gives the two targets and compiler
selection for a functional rebuild.

```sh
bazel --batch --ignore_all_rc_files build --jobs=1 \
  --@rules_rust//rust/toolchain/channel=nightly --define=checked=off \
  --@rattle//bazel:rattle=@rattle//:bootstrapped \
  --execution_log_json_file="${LOG:?}" //numeric:numeric_probe //dock:dock
```

Run the earlier replay recipe from the separate checker tree at
`7184a006` with the independently checked numeric program and digest.
Then run the coefficient check. For controlled docking replay, use a
fresh output directory, set `PANEL` to the checked block's directory
containing the three system subdirectories, and use absolute paths.

```sh
set -eu
python3 -B -c 'from bench.check_bins import check; import sys; print(check(sys.argv[1]))' "$PROBE"
mkdir "${DEST:?}"
for system in 1G9V 1S19 2BSM; do
  src="${PANEL:?}/$system/plain"
  dst="$DEST/$system"
  mkdir "$dst"
  env -i LC_ALL=C "${DOCK:?}" <"$src/request" >"$dst/response" 2>"$dst/stderr"
  test ! -s "$dst/stderr"
  cmp "$src/response" "$dst/response"
done
```

### Controlled evidence

The cold build completed 86 Bazel actions. Independent readback covered
42 source files, including 35 dock inputs and three additional numeric
inputs, 23 project actions and 40 named products. Each final executable
matched its corresponding verdict. This checks the recorded graph and
specific bytes, with the compiler and external dependency chain trusted.
Keep the archive and panel under access control. The identifiers below
are SHA-256 digests for checking this attempt.

| Object | SHA-256 |
|---|---|
| Archive manifest | `77e6a0bfe0604b44b2238e37d5867fdd8125948d4db20759dcd302e4c18a1dd3` |
| Compiler | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Project action log | `8cd5620900a2ea8a759a2fe56a23a8061b878391a874cef91713d7882ff8ae6d` |
| Independent readback | `3e265976ef74926f0bf088ee20a2c1282168ed45a9ce7fd0f14005d246655c9d` |
| Contact theorem | `18d894747b57a393e0fff6b2b5921831a3ded015bcbdc7e8b3ea2130ae751e3f` |
| Numeric probe | `125a967b45116a5d97f17889c0161a0a38f12f5d34ed06f1bd224d8f15eae769` |
| Numeric receipt | `cb0447901abca9c13c2b602c3b2c10ef6b244a0363c6380c683e54addc9f1a07` |
| Dock | `1c434c382186dc70e652f85a5486ee06e02d83c159072b186b22274768dafc35` |
| Historical dock | `23aa7eb8c112c044dfc6702859eb26c4cf3638469652415b3e51d896b27044db` |
