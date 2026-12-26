# What the CPU preview established

Research closeout, 26 December 2026. We studied how far a checked numerical
kernel can carry a scientific claim through a real docking program.

**14.81% of whole-command CPU time** was attributed to reviewed instruction
starts in function families with local contracts, direct implementation
mutation checks and independent numerical tests. Counting the shared
exponential as well gave 24.16%. Neither number proves that every execution
met its mathematical premises. The proportion for which all runtime premises
hold is unknown.

The frozen preview reduced command CPU time by **37.42%**. The experiment
could not establish preserved pose quality. The development study is closed
with those limitations. There is no new engine release.

## Reproducing the preview

Use a trusted checkout of the current main branch for the
[replication scripts](../examples/preview-replay/START.md). They fetch the
[original release assets](https://github.com/zhengh96/Uni-Dock-Rattle/releases/tag/v0.1.0-cpu-preview).
The scripts were added after the tag. The public tag commit is
`26234a8d450b6630f8eae1e5ec5280a34f134e8d`. The export identifier 6ed20966
refers to the source used for the preview.

| Object | SHA-256 |
|---|---|
| Linux CPU archive | `fe006ad26eb647259638ed9a035143edbf2633c5ea73ed7a93118ed1b3391a5c` |
| Published manifest | `9dcab3015622a81fd8cb0ab2afea34c79ac5de92ebc35b38dd37e307330e93f2` |
| Numerical executable | `1c434c382186dc70e652f85a5486ee06e02d83c159072b186b22274768dafc35` |
| Source archive | `3a7edebb2ca6249e0ffb557472266120c2541dd8abb308ae6b9fbab5a100736f` |

On Linux x86-64 with AVX2, CPython 3.12 with venv and SQLite serialization,
curl and the system libraries for RDKit, allow 2 GiB and start in the
checkout root. Set `TMPDIR` to a trusted location outside the checkout that permits
execution. Save each printed report digest independently and enter it at
the corresponding prompt. Only use the verification commands on your own
trusted run directories.

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
cp -R examples/preview-replay "$work/"
cd "$work/preview-replay"
sha256sum -c INVENTORY
python3.12 -IB rerun.py run attempt
read -r -p 'REPORT_SHA256> ' pin
python3.12 -IB rerun.py verify attempt "$pin"
python3.12 -IB controls.py attempt "$pin"
```

For the optional TYK2 example, confirm permission to use the upstream inputs
before continuing in the same shell.

```bash
python3.12 -IB tyk2.py attempt "$pin" tyk-run
read -r -p 'TYK2_REPORT_SHA256> ' tyk_pin
python3.12 -IB tyk2.py attempt "$pin" tyk-run --check "$tyk_pin"
```

Each example runs twice and expects three poses per run. The expected
[SDF digests for propane](../examples/preview-replay/README.md) and
[TYK2/EJM42](../examples/preview-replay/TYK2.md) differ. The TYK2
[hydrogen-label inconsistency](https://github.com/dptech-corp/unidock-agent/issues/4)
limits the case to a compatibility test. Please retain failures, exit codes
and environment details. The scripts do not upload results. If reporting a
replication, review and redact paths, identities and logs before sharing.
The [receipt template](../examples/preview-replay/RECEIPT.md) separates
technical results from operator independence.

### Replication outcomes

- The project team installed the public assets in a fresh virtual environment
  and reproduced both examples. A subsequent fresh download timed out on
  the source archive, including the fallback API, and exited 2. The TYK2
  extension passed with previously verified release files, a new offline
  dependency installation and freshly downloaded upstream inputs. Nine
  negative controls for the base tool and five for the extension passed.
- On another host the published package reproduced all 1,188 candidate
  first-run SDFs byte for byte, covering 11,253 poses. This used controlled
  inputs. The benchmark package had two different notice files among 25
  manifest entries. Its executable and launcher matched the public ones.
- A clean tag checkout reused verified offline toolchain and dependency
  caches. The first build was interrupted for an undetermined reason.
  On retry the numerical executable matched and 174 implementation
  mutations failed their checks. **The package comparison exited 1.**
  Of 25 files, only THIRD_PARTY_NOTICES differed, with two attribution
  lines and 199 line endings changed. The rebuilt manifest begins
  `8f16c1c5`. Both rebuilt examples reproduced the SDFs, with different
  full receipts. We did not establish a byte-identical release archive.
- No independent third-party receipt was available at closeout. Public
  examples test installation and repeatability. The private panel,
  per-request records, raw profiles and full evaluation are unavailable
  from this repository. The following numbers are aggregate research
  results, not independently reproducible from the examples alone.

## Paired redocking

The reference was [unidock-agent 0.4.8 at bd2c5a87](https://github.com/dptech-corp/unidock-agent/tree/bd2c5a876ac95e2047f53b2faf5c34325614fa6e).
The newer upstream main branch was not benchmarked. We fixed 396 previously
seen PoseBuster systems, seeds 1234567, 20261219 and 77237, and identical
YAML for each pair. Each screen/fast request used one CPU, 64 chains,
20 proposals per chain and up to ten poses. Four alternated rounds per
arm gave 9,504 commands on one Xeon Platinum 8582C host across three
pinned lanes. Repeated outputs agreed within each arm. All requests,
including short lists, remained in the denominator.

The first round supplied 11,200 reference and 11,253 candidate poses.
Strict means symmetry-corrected heavy-atom RMSD below 2 Å in the receptor
frame without alignment. Valid requires all 27 non-RMSD PoseBusters 0.6.5
checks. Joint requires **the same pose** to satisfy both. Combining
separate best poses at rank five would falsely add 14 and 13 successes,
respectively. Each endpoint counts requests with at least one hit in
the first K positions out of 1,188 requests.

| Endpoint | Reference | Preview | Gained / lost | Change (pp) | 95% interval (pp) | One-sided 95% lower bound (pp) |
|---|---:|---:|---:|---:|---:|---:|
| Strict@1 | 450 | 466 | 162 / 146 | +1.35 | −1.43 to 4.21 | −1.01 |
| Strict@5 | 539 | 561 | 177 / 155 | +1.85 | −1.09 to 4.88 | −0.59 |
| Strict@10 | 563 | 583 | 183 / 163 | +1.68 | −1.35 to 4.71 | −0.84 |
| Valid@1 | 1137 | 1139 | 40 / 38 | +0.17 | −1.26 to 1.68 | −1.09 |
| Valid@5 | 1181 | 1181 | 1 / 1 | 0 | −0.25 to 0.25 | −0.17 |
| Valid@10 | 1182 | 1182 | 0 / 0 | 0 | 0 to 0 | 0 |
| Joint@1 | 436 | 451 | 159 / 144 | +1.26 | −1.52 to 4.12 | −1.18 |
| Joint@5 | 523 | 546 | 177 / 154 | +1.94 | −1.01 to 4.97 | −0.59 |
| Joint@10 | 547 | 568 | 183 / 162 | +1.77 | −1.35 to 4.88 | −0.84 |

We resampled 396 systems with replacement 10,000 times, keeping all three
seeds and both arms together (PCG64, seed 941021). Sorted positions 250
and 9,750 give the two-sided interval and position 500 the lower bound.
These are marginal intervals. Eight bounds fell below the required zero.
The sole pass had no discordant requests. A retrospective integer
convolution of the per-system net-hit distribution gave a Joint@1 lower
bound of −1.09 pp and the same decisions for all nine endpoints.
The evaluator emitted 744 charge warnings and wrote one energy-ratio
column twice. We retained the frozen final-column definition.

In a separate trace replay, 91 of the 144 Joint@1 losses had no
distance hit at any of five checkpoints from local proposals to the
final pool. The reverse count was 113 of 159. In 49 systems the
direction changed across seeds. The checkpoints cannot exclude hits
between observations. Reranking alone could recover at most the 21
losses with a joint hit elsewhere in the returned list.

## Command timing

For each request and arm, sum the middle two of four times. Divide the
reference sum across all requests by the preview sum. The same paired
system resampling gave the following estimates.

| Clock | Reference / preview | 95% interval | One-sided lower bound | Reduction |
|---|---:|---:|---:|---:|
| Process tree CPU | 1.59784 | 1.57622–1.61948 | 1.57979 | 37.42% |
| Sum of command wall times | 1.59160 | 1.57015–1.61288 | 1.57366 | 37.17% |

The wall sum is distinct from parallel elapsed time. Two systems were
slower on each clock. A diagnostic replay counted equal proposals but
88,870,644 versus 83,574,766 evaluation callbacks. The experiment
establishes lower command time at the specified settings. It does not
isolate a language effect or demonstrate equal-quality acceleration.

## Execution attribution

The ordinary timed commands had no sampler. Separate replays checked
output identity and credited only exact instruction starts. The
[historical protocol](verified-share.md#counting-and-evidence) uses the
numerical process. The whole-command experiment adds the launcher,
worker and system CPU cost.

| Reviewed starts | Whole-command user samples hit | Estimated seconds | Share of all command CPU (95% interval) | Numerical process hits / 3,581,353 user samples |
|---|---:|---:|---:|---:|
| 70 including shared exp | 913,563 | 919.42 | 24.16% (24.00–24.30%) | 913,871 (25.52%) |
| 58 excluding exp | 560,108 | 563.70 | 14.81% (14.68–14.94%) | 559,050 (15.61%) |
| 45 also excluding Gaussian | 357,471 | 359.76 | 9.45% (9.33–9.58%) | 356,878 (9.96%) |

For each command multiply user seconds by the hit fraction of all its
user samples. Sum those products and divide by 3,805.827267 CPU seconds
including 26.390324 system seconds. All 3,755,298 user samples stayed
in the calculation. The external collector was excluded. The nominal
997 Hz clock delivered 993.61 Hz. Intervals use linear 2.5% and 97.5%
quantiles of 10,000 paired system resamples. These intervals cannot
bound sampling aliasing or instruction skid.

The separate numerical replay paired 1,188 instrumented requests with
1,188 uninstrumented requests under an adapter. Sampling coincided with
0.58% more numerical user time and 2.35% more wrapped command CPU time.
For the 58 starts the pooled user-sample interval was 15.50–15.72%.
The 45-start numerical count is a retrospective subtraction. Neither
replay could observe throttling. Short interference remains possible.

Shared exp lacked a direct implementation mutation in this build.
Gaussian code has multiple callers. Even the narrowest set does not
identify every argument or branch. For example, a [pair energy error
bound](pair-binding.md) assumes a represented input domain and eleven
postconditions. A [strict contact](contact-radius.md) can round to 8 Å
despite being inside. The [receptor crop](cartesian-crop.md) needs
spatial premises beyond the ligand mean. Execution attribution alone
cannot discharge these obligations. The proof kernel, trusted native
operations, compiler, machine arithmetic and sampler remain in scope
for trust. See the [algorithm matrix](cartesian-objective.md).

## Remaining engineering limits

The preview Python wrapper can serialize a NumPy atom selection containing
only index zero as empty. For this case use a nested Python integer list
such as `[[0]]`. This was observed before numerical execution. It does
not explain the CLI comparison. A historical Python 3.10 compatibility
run had 170 passes, four failures and six skips. A full replacement has
not been established.

Subsequent unpublished research traced ordered Cartesian writes through a first
accepted rigid step, inverse-BFGS updates and retry budgets under explicit
assumptions. It also identified edge cases involving unordered curvature
tests, nonfinite reciprocals and recovery after a nonfinite update.
These edge cases used synthetic callbacks. Their occurrence in molecular searches is unknown.
Those changes are outside this frozen executable and its measurements.
Full end-to-end verification, unseen-panel quality, screening throughput,
independent installation by a third party and complete distribution
review including container layers remain open.
