# Verified Rattle CPU time share

For the frozen CPU preview see the [396-system measurements](cpu-preview-results.md#execution-attribution).
The numerical process and the complete command have different denominators.
The records below refer to earlier experiments.

**Evidence status.** This tree contains none of the raw sample streams,
instruction maps, plans, result records or replay readers and tests
behind the percentages on this page. Every sample count and share below
is a historical summary of private records, not included in this release.
None of them can be checked or replayed from this tree alone. The
attribution rules in [counting and evidence](#counting-and-evidence)
remain the specification for any new measurement.

The EXPORT03 development measurement (private record, not included in this release) recorded
10,078 / 40,722 samples (24.7483%) at the reviewed instruction starts
for the cold build of `7ce4ea05`. The release gate remains open.

Report this execution measure alongside the scientific algorithm evidence.
Preserve the five release criteria independently. Every update includes this measurement or
the word **unmeasured**. Give the actual sample counts, not a fraction of
files, declarations or functions. A measured development build has zero
eligible samples when it uses the Rust oracles.

The first native measurement (private record, not included in this release) on the CPU 2 series
counts 698 of 16,646 samples, or **4.1932%**. Only the independently
reviewed direct Gaussian arithmetic qualifies for that series.
The expanded review (private record, not included in this release) counts the same Gaussian
instructions, the radial projection and the signed displacement with
squared distance, giving **1,838 / 16,646 (11.0417%)** on the same streams.

The inlined pair build (private record, not included in this release) measured **3,946 / 17,704 (22.2887%)**
and **3,324 / 13,595 (24.4502%)** on two captures of the same panel
with the same three groups. Report both runs separately.

Adding the verified short exponential path (private record, not included in this release) to the
same captures brings those counts to **5,930 / 17,704 (33.50%)** and
**4,747 / 13,595 (34.92%)**. The seeded build (private record, not included in this release) at
`3746d75` counted **6,899 / 20,902 (33.01%)** with all four groups.

## Filtered poses on the fixed panel

The a96d329 plan, `evidence/native-a96d329/axes-plan.json` (private record, not included in this release), binds the
Rattle compilation and numerical checks to the three original captures.
The cold build completed 117 actions. Separate tests rejected 60 incorrect
implementations with exit code 1 and the expected goal diagnostics.
The whole-program verdict, package executable and sampled image match.

| Case | Gaussian | Squared distance | Projection | Shared exp | Eligible / total |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1G9V | 158 | 136 | 472 | 340 | 1,106 / 3,136 |
| 1S19 | 393 | 323 | 1,156 | 827 | 2,699 / 7,382 |
| 2BSM | 170 | 96 | 425 | 300 | 991 / 2,963 |
| Pooled | 721 | 555 | 2,053 | 1,467 | 4,796 / 13,481 |

The same streams yield 721
samples for direct Gaussian arithmetic, 3,329
including geometry, and 4,796
including shared exp (private records `evidence/native-a96d329/result.json`, `displacement.json` and `exponential.json`, not included in this release). The last estimate is **35.58%**. All 8,685 ambiguous
events remain in the denominator. A timer interrupt can register at a
nearby instruction. The estimate attributes samples by observed address
and does not measure individual instruction latency. The difference from
the seeded build does not establish an increase in true CPU share.
The same 37 addresses per build are eligible by operation, with different
absolute locations. The final filtering code has no attribution.
The 1G9V regression (private record, not included in this release) remains.

The replay test `tests/test_chain_replay.py` and the raw streams are
private records, not included in this release. To obtain fresh
measurements, follow the collection protocol (private record, not
included in this release) and review all identities and disassembly anew.

## Receptor surface arithmetic

The surface replay reader `bench/surface_replay.py` (private, not included in this release) adds only the three
arithmetic instructions in the receptor loop of `Search::cartesian`.
All denominators and the prior results above remain unchanged.

| Image | Square root | Rounded radii sum | Gap | Additional events | Eligible / total |
| --- | --- | --- | --- | ---: | ---: |
| 3746d75 | 0x4e837 | 0x4e844 | 0x4e84a | 216 | 7,115 / 20,902 (34.04%) |
| a96d329 | 0x4f7f7 | 0x4f804 | 0x4f80a | 120 | 4,916 / 13,481 (36.47%) |
| 7b3deb8 | 0x4fd87 | 0x4fd94 | 0x4fd9a | 217 | 6,980 / 21,079 (33.11%) |

Each row rests on that image's `surface.json` (private record, not included in this release).

For a96d329 the additional events are 26, 66 and 28 in panel order.
For 3746d75 they are 63, 109 and 44. The three new instruction starts
are disjoint from the first 37. The check requires the two loads and
the spill surrounding the arithmetic, without counting them.

In all three images the preceding squared distance ends in xmm0.
The strict test preserves this register on the fast path. The fallback
saves and restores it across the exact distance call. The accepted branch
indexes a 72-byte site by nine times its index at scale eight. The site
radius is at byte 8. The ligand radius goes into xmm3, the root into xmm1,
the sum with the receptor radius into xmm3, then xmm1 minus xmm3 into
xmm0. This matches the [Rattle contract](../physics/src/lib.rt) including
the parentheses. The [contact_gap theorem](../roundoff/src/Lib.antt)
bounds the absolute error by 2⁻³⁷ Å against exact distance minus the sum
of the two represented radii. It requires canonical finite coordinates
with absolute values at most 16,384 Å, radii in [17/16, 5/2] Å and
exact squared distance below 64 Å². A profile cannot certify operands.

The [native oracle](../bench/check_surface.py) replays 14,666 rows including
7,766 accepted contacts and 6,152 cases where naive rounded cutoff
comparison fails. The corrected test gave zero disagreements. The probe
exports the root and gap. Zero-distance pairs indirectly exercise the
rounded sum. The cold gate separately rejects a wrong root, wrong sum
and reassociated subtraction. No comparisons, branches, internal pairs
or fallback arithmetic enter this extension.

The archived checks `tests/test_surface_panel.py`, the replay reader and
the a96d329 plan and `surface.json` are private records, not included in
this release, so the surface counts cannot be replayed from this tree.

## Fixed panel

Run Astex 1G9V, 1S19 and 2BSM with the benchmark input manifest, seed
1234567, single-thread fast search, angular H bonds, 10 output poses,
5 refinement steps and fixed CPU affinity on the Linux x86-64 study host.
The earlier CPU 70 controls and the CPU 2 native series are separate. Preserve the YAML, DMS and numerical request hashes and the result
files. Compare sampled and unsampled execution of the very same ELF for
identical requests and outputs. A new platform or panel starts a new
series. Publish all rows, including failures, plus an aggregate only
when every case completed and no events were lost.

## Counting and evidence

Collect CPU-clock events at 997 Hz during the numerical executable from
exec to exit, across all threads. Count each user-mode event once.
Keep external libraries, runtime, unknown locations and ambiguous inline
frames in the denominator. Exclude kernel execution, idle time, the Python
dispatcher and evaluation. Report end-to-end elapsed time separately.
For each case and the pooled sample counts, divide the number of eligible
events by all events. Pool by summing the two counts before dividing.
This estimates the share of user CPU time. Give raw counts and do not
treat adjacent samples as independent replicates.

Attribute only the current instruction to one nonoverlapping verified
function range. Exclude caller frames and unverified callees. Mark
unresolved or inlined code uncredited until independently mapped. A
positive attribution requires all of the following.

1. A domain-specific contract, numerical assumptions, error theorem,
   independent numerical oracle and a rejected implementation mutation.
2. A checked implementation with the proof and contract artifacts bound
   to reviewed source, compiler identity and its pinned libraries.
3. Native whole-program compilation with a checked verdict, retained
   action log, SHA-256 agreement of verdict and published ELF and no
   unproved build, foreign substitution or fallback.
4. A reviewed ELF instruction map and samples in the mapped range on
   real requests. Retain source, binary, collector, workload and raw
   sample digests. A probe-only run cannot demonstrate docking coverage.

## Score reuse on the same inputs

The 7b3deb8 plan, `evidence/native-7b3deb8/axes-plan.json` (private record, not included in this release), binds a fresh
117-action native build, 60 rejected mutations and the integrated probes
to the previously recorded CPU 2 traces. The published program and verdict
match the sampled image. This revision predates the two additional strict
endpoint checks. Neither comparison nor any score reuse code is counted.

| Case | Gaussian | Squared distance | Projection | Shared exp | Surface | Eligible / total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1G9V | 296 | 279 | 423 | 564 | 57 | 1,619 / 4,933 |
| 1S19 | 713 | 739 | 1,029 | 1,284 | 113 | 3,878 / 11,557 |
| 2BSM | 296 | 233 | 366 | 541 | 47 | 1,483 / 4,589 |
| Pooled | 1,305 | 1,251 | 1,818 | 2,389 | 217 | 6,980 / 21,079 |

The same traces contain 1,305 Gaussian,
4,374 including geometry
and 6,763 including exp
events before surface attribution (private records `result.json`, `displacement.json` and `exponential.json` of 7b3deb8, not included in this release). The final estimate retains 14,099
ambiguous samples. Every sampled request, response and ligand SDF was
byte-identical to its a96d329 counterpart. The original and revised
comparison records (private records, not included in this release) include
sampled and unsampled output digests. The drop from 36.47% to
33.11% uses the same 40 operations and different runs and code layouts.
Use the separate score reuse timings (private record, not included in this release) for performance.

The replay tests for this capture (`tests/test_chain_replay.py`,
`tests/test_surface_panel.py`) and its raw folder are private records,
not included in this release.

## Capping and local gradient updates

Replaying the same three sets of samples with 17 more arithmetic
starts (reader `bench/gradient_ops.py`, private, not included in this release) gives the following disjoint counts.
The primary estimate on the latest measured executable is **33.42%**.
Every row retains its original denominator, including ambiguous events.
Each row rests on that build's `gradient.json` (private record, not included in this release).

| Build | Prior 40 | Cap by case | Local update by case | Eligible / total | Share |
| --- | ---: | --- | --- | ---: | ---: |
| 3746d75 | 7,115 | 13, 52, 9 | 0, 0, 0 | 7,189 / 20,902 | 34.39% |
| a96d329 | 4,916 | 15, 33, 7 | 0, 1, 1 | 4,973 / 13,481 | 36.89% |
| 7b3deb8 | 6,980 | 10, 45, 10 | 0, 0, 0 | 7,045 / 21,079 | 33.42% |

In panel order, 7b3deb8 has 1,629 / 4,933, 3,923 / 11,557 and
1,493 / 4,589. A total of 14,034 events remain ambiguous. Adjacent
branches, spills, the attached atom and the final gradient reduction
receive no samples from this extension.

The three reviewed blocks have identical bytes relative to the first
projection division. The cap loads 10.0 from the constant pool through
either wall branch into the stack slot at 0x340. On positive energy
the six operations evaluate the denominator, ratio, squared ratio,
energy and two partials in xmm6, xmm8 and xmm4. The denominator adds
the two finite terms in reversed operand order. The radius guard
selects either the projection or three zeros. The local x addition
is shared. A zero direction partial selects two more additions. The
other branch uses two radial additions, three products and three final
additions. Both paths are included in the count of 11 distinct sites.
Byte checks include the intervening jumps. Register data flow and
compiler correctness still rely on disassembly review and toolchain trust.

For finite canonical inputs with energy magnitude at most 2,048 and
partials at most 8,192, the [cap alone](../roundoff/src/CappedPairRoundoff.antt)
has energy error at most 2⁻³⁴ and partial errors at most 2⁻³¹ relative
to the represented inputs. The pair error bounds (private record, not included in this release)
also require the stated charge, weight, geometry and Near64 conditions.
For the local update (private record, not included in this release), the component error is at
most 2⁻²² + 2⁻²⁸ on represented inputs in that domain, before propagating
errors in the supplied terms. The profile cannot certify that every
input meets those bounds. Each replay checks 14,736 search gradients,
6,690 updates, 108 and 23 refusals respectively, and the original native
mutation logs. That replay, `tests/test_gradient_ops.py`, is a private
record, not included in this release.

### Independent execution check

All 17 positions were reached on each of the three 7b3deb8 requests,
although none of the local update positions received a timer sample.
A separate GDB 12.0.90 run used temporary breakpoints on the packaged
numerical executable. Each run exited normally with the original
response bytes. Receipts and first hits in `evidence/native-7b3deb8/reach` (private record, not included in this release)
link the diagnostic to the recorded requests and responses. The logs
preserve the order of first encounters. The three orders coincide.
Do not add these hits or any debugger time to a profile.

For each case copy its recorded numerical input to `request` in a
fresh directory. Set `DOCK` to the absolute path of the 7b3deb8
executable, `TRACE` to the absolute archived reach directory and
`SAMPLED` to the original case's sampled directory. The script is
specific to this executable's entry point and instruction offsets.

```sh
set -eu
echo 'bb1e62302f866f105f484c23e6cb444e54c6496deae9f6bb24bc6042b1ae688d  '"$DOCK" | sha256sum -c -
cp "$SAMPLED/request" request
DEBUGINFOD_URLS= gdb -nx -q -batch -iex 'set auto-load off' -iex 'set debuginfod enabled off' \
    -x "$TRACE/run.gdb" --args "$DOCK" >gdb.log 2>&1
cmp response "$SAMPLED/response"
grep '^reach ' gdb.log >observed.trace
cmp observed.trace "$TRACE/$(basename "$(dirname "$SAMPLED")").trace"
```

## Repulsion and intramolecular projection

The replay reader `bench/contact_arithmetic.py` (private, not included in this release) extends the same 57 sites by six
scalar operations for the receptor overlap and four for the ligand pair
projection. They are disjoint across all three inspected images.

| Native source | First 57 | Overlap | Internal projection | Combined | Share |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3746d75 | 7,189 | 169 | 134 | 7,492 / 20,902 | 35.84% |
| a96d329 | 4,973 | 82 | 151 | 5,206 / 13,481 | 38.62% |
| 7b3deb8 | 7,045 | 209 | 152 | 7,406 / 21,079 | 35.13% |

Each row rests on that build's `contacts.json` (private record, not included in this release).

On 7b3deb8 the per-system counts are 1,734/4,933, 4,069/11,557 and
1,603/4,589 in panel order. All 13,673 remaining events stay in the
denominator. The numerical code, inputs and sampling are unchanged.
This extension measures attribution only.

For the 7b3deb8 verdict use the disassembly of the Cartesian search.
The call at 0x5009f returns the Gaussian terms. Its accumulated energy
and slope are reloaded at stack offsets 0x140 and 0x148. The comparison
and branch at 0x500ad and 0x500b6 select gap (0x5022a) or zero (0x500bc)
in xmm3. The operations beginning at 0x5024e evaluate the penalty
(w gap) gap and add it to the energy, then add (2 w) gap to the slope.
The reviewed constant at 0x52440 is exactly two.
[Repulsion proofs](../roundoff/src/Repulsion.antt) concern represented
inputs. The component, energy and slope checks require absolute input
bounds 6, 1, 4 and 128 for gap, weight, base energy and slope respectively.

In the ligand-pair loop, after the scaled pair and soft cap,
0x51101 through 0x51111 select the nonzero branch. At 0x5111d the
capped radial partial is divided by the represented radius and multiplied
by the three displacements, in order. The report labels this call site
`physics::internal_gradient::radial_projection`. The map excludes loads,
compares, the zero path, all surrounding accumulator updates and jumps.
See the projection conditions (private record, not included in this release) and the
[composition](../roundoff/src/GradientPipeline.antt). Instruction
addresses cannot establish numerical premises or verify register
allocation. The compiler and inspected register mappings are trusted.

The debug runs, `evidence/native-7b3deb8/contact/receipts.json` (private record, not included in this release), use two
separate GDB scripts. Run the preceding procedure with `TRACE` set to
that contact directory, using `first.gdb` or `overlap.gdb` in place of
`run.gdb` and the corresponding `SYSTEM-first.trace` or
`SYSTEM-overlap.trace`. The first penalty in all three systems was zero.
The second script waits for the overlap branch before recording the
penalty. Both programs capture the inputs and results of the first
nonzero-radius internal projection. The six debugger runs reproduced
the responses. Independent checks use the recorded words as inputs
and compare all outputs bitwise, also testing the rational error bounds.
Debug runs receive no timing or sample credit.

The raw checks, `tests/test_contact_arithmetic.py` and
`tests/test_gradient_ops.py` (private records, not included in this
release), reran the native repulsion and internal gradient probes from a
digest-verified, unlinked file, compared them to the cold records and
repeated the earlier sample checks. They kept the 250 internal branch
differences, including 224 caused by scaling to zero.

## Continuous validation

Run development, proofs and the native gate independently. Repeat the
native gate and profiling after implementation, proof, toolchain or
configuration changes. A missing compiler or unsupported platform leaves
the native result outstanding. A successful development workflow cannot
authorize release. Maintain a per-kernel table listing scientific property,
checked implementation, compiled binary and exercised range separately.
Begin with both Gaussian energy contributions and their radial derivative.
Include independent scientific regressions and same-host timing without
sampling for each release candidate.

The receptor projection replay (private record, not included in this release) extends the original
Gaussian analysis for one reviewed executable. Preserve the direct
Gaussian-only series alongside the expanded sample counts.

## Two strict comparisons on 22c31bc

Replaying the same raw panel, `evidence/native-22c31bc/edges.json` (private record, not included in this release),
adds the two scalar comparisons at offsets 0x50895 and 0x5089f. The
67-start measurement of the panel replay (private record, not included in this release) is preserved. The disassembly
review binds the squared distance, the constant loads for 64 ± 2⁻⁴⁰ Å²,
both reloads and the branch targets. Only the two comparison starts
qualify. Loads, jumps, exact fallback, direction logic and address
arithmetic remain uncharged.

| Astex | Previous | Inner | Outer | Eligible / total |
| --- | ---: | ---: | ---: | ---: |
| 1G9V | 1879 | 70 | 25 | 1974 / 5101 |
| 1S19 | 4222 | 213 | 65 | 4500 / 11951 |
| 2BSM | 1730 | 74 | 36 | 1840 / 4868 |
| Pooled | 7831 | 357 | 126 | 8314 / 21920 |

The pooled estimate is 37.93%. There are 13,606 unassigned events.
The probe tests 776 values, including 193 uncertain ones. Both closed-edge
alternatives must fail the Rattle contracts. The mathematical implication
for finite inputs is in [Band](../roundoff/src/Band.antt). Attribution
assumes the reviewed compiler output, instruction semantics and sampling
protocol. It establishes neither speed nor coverage of the surrounding
algorithm. The direction inputs of the panel replay and its test,
`tests/test_contact_edges.py`, are private records, not included in this
release. The separate capture below uses the same binary layout.

## Normalized-ray production build

The 0ffef7d plan, `evidence/native-0ffef7d/axes-plan.json` (private record, not included in this release), changes both the
Gaussian call displacement and the Cartesian instruction addresses.
The official build completed 117 actions and rejected all 72 named wrong
implementations. The sampled binary SHA-256 is
`47cbcc985f2107c3bbf598e0c3922b49cd7591fc941d750bed0ad7b2eb657308`.
The two panels were captured separately. Their six raw streams have distinct
SHA-256 digests. Use the same seed
1234567 and core 2. Sample user CPU time of the native numerical process
across its threads at 997 Hz. Count each sample once by the exclusive
instruction address, preserving every ambiguous event in the denominator.

| Astex | 67 starts | Inner | Outer | 69 starts / total |
| --- | ---: | ---: | ---: | ---: |
| 1G9V | 1,883 | 91 | 30 | 2,004 / 5,218 |
| 1S19 | 4,389 | 215 | 69 | 4,673 / 12,199 |
| 2BSM | 1,796 | 70 | 20 | 1,886 / 4,881 |
| Pooled | 8,068 | 376 | 119 | 8,563 / 22,298 |

The 67-site result (private record `evidence/native-0ffef7d/contacts.json`, not included) is 36.18%.
The 69-site result (private record `evidence/native-0ffef7d/edges.json`, not included) is 38.40%,
leaving 13,735 ambiguous samples. The two results use the same streams.
The additional 495 events are from the comparison sites. The new ray
does not receive time credit. Sampling variation and different instruction
layouts preclude a speed or scientific conclusion from these percentages.

The original streams, the replay tests `tests/test_contact_edges.py` and
`tests/test_ray_panel.py`, and the hashes and summaries they checked are
private records, not included in this release. Recollecting the profiles
produces different raw samples.
