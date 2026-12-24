# SHORT01 • Why two short TYK2 searches differ

Verified Rattle CPU time share was unmeasured. On this exposed EJM42
case the two scorers agreed to the printed precision on **both** short
search structures. Swapping structures changed either score by
127.012 kcal/mol. The historical gap was 127.010 kcal/mol. The structures
were 27.565 Å apart in the receptor frame. The candidate structure carries
a large repulsive term. The experiment cannot identify the first differing
internal move or establish docking quality.

The [plan](short-search-plan.md) was committed before the new calls, with
a correction identifying the weights for atom decomposition in `f50af1a`.
SHA-256 `3ca3cd6f1a01e6eddadce82dcec22078d84720651aff858033ba533ee43dea61`.
The primary contrasts meet their numerical thresholds. **The overall
check failed.** The [runner](../bench/short_search.py) requires a clean
ledger to set `structure_dominates`. Two additional extreme controls failed
the printed sum check. The original flag remains false and exit status 1
is retained below.

## Same-coordinate comparison

R denotes the original CPU, C the candidate. All scores and energy terms
are in kcal/mol. All four short and warm SDFs reproduced the historical
SHA-256 values in the runner. Both readers saw the same ordered 35-atom,
36-bond ligand graph, including all hydrogens. We checked elements, charge,
ordered bond endpoints and orders, empty ligand name and rank. This does
not identify hidden labels or exclude exchanges of equivalent atoms.

| Source, rank 0 | Original pose score | Inter | Intra | Box | Fixed R | Fixed C | Fixed affinity R and C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMS | −2.758 | −2.925 | 0.168 | 0 | −2.758 | −2.758 | −2.764 |
| Short R | 0.510 | −0.226 | 0.736 | 0 | 0.509 | 0.509 | −0.268 |
| Short C | 127.520 | 126.965 | 0.555 | 0 | 127.521 | 127.521 | 103.082 |
| Warm R | −5.419 | −5.597 | 0.178 | 0 | −5.419 | −5.419 | −4.965 |
| Warm C | −5.465 | −5.643 | 0.178 | 0 | −5.465 | −5.465 | −5.004 |

The short score difference decomposes as +127.191 intermolecular,
−0.181 intramolecular and zero box penalty. Summing 35 printed
`atom_repulsion` values gives 0.0399 for R and 141.4192 for C. Attractive
terms offset part of the latter. At the shared fixed coordinates, both
engines give respective repulsion sums 0.0399 and 141.4205. This locates
the large numerical contribution in the pose score. The search objective
and the reported affinity use their own weights.

The nine selected coordinate requests include seven distinct arrays.
Each includes 105 exact decimal expansions of binary32 values and was
read back from SQLite against its source. Both engines emitted identical
printed coordinates per request. Largest component difference from the
submitted value was below 0.00000191 Å. Each short search minus its own
fixed replay was +0.001 for R or −0.001 for C. These residuals include
serialization and any recomputation effects. The fixed scores for
`wide` rank 1 were 155.413 on both engines for R's structure, and 197.831
on R versus 197.830 on C for C's. This last comparison rules out a claim
of exact printed equality on the entire panel.

## Search opportunity and observed selection

Each row shows all emitted `vina_pose_score` values in rank order and the
minimum possible maximum receptor-frame RMSD over rank permutations on
22 ordered heavy atoms. No alignment or symmetry remapping.

| Condition | R | C | RMSD (Å) |
| --- | --- | --- | ---: |
| short | 0.510 | 127.520 | 27.565 |
| warm | −5.419 | −5.465 | 0.017 |
| input | −2.758 | −2.758 | 0 |
| starts | 192.310, 3408994.750 | 184766.449, 988456.282 | 25.729 |
| wide | 0.510, 155.413 | 127.520, 197.831 | 27.565 |
| raw | 178.637, 3408996.250 | 142.092, 308972.189 | 26.635 |
| local | 12.051, 158.010 | 1036233.722, 11855165.600 | 23.338 |
| refine8 | −0.342 | 25.172 | 31.038 |
| mc8 | −0.893, −0.624 | −1.406 | unequal counts |

Widening retention produced two structures per engine. Each engine's first
pose matched its own short output on all recorded fields. Both scorers
preferred the first over the second in each widened set. A missed better
second pose in those sets cannot explain the short gap. Separate one-row
replays reset the rank-zero intra reference for affinity. They test pose
scores directly. Affinity for a second pose in a multi-pose SDF can change.

The same seed yields different zero-step structures. Upstream `bd2c5a8`
uses `std::mt19937` and a per-pose seed in
`unidock/unidock_engine/src/cpu/{random_cpu.h,mc_cpu.cpp}`. The candidate
`0ffef7d` uses an integer stream in `physics/src/search.rs` lines 28–35,
153–175 and 201–233. For this setup its odd chain can also probe other
centers only when MC steps are positive. Thus `starts` does not recover
both initial states of the search. With one randomized step the first
mutation enters each chain without a probabilistic rejection, assuming
normal completion. A warm run also considers a locally optimized input.
Changing the flag changes both the start and this opportunity.

The box penalty dominated both candidate `local` outputs. Both candidate
`wide` outputs after one refinement step have zero printed box penalty.
Neither rank nor final SDF identifies the same chain across runs. The
fixed eight-step contrasts show strong sensitivity to additional search
or refinement. They cannot isolate the random stream, local solver,
selection and hydrogen placement as separate causes. See the candidate
`physics/src/pipeline.rs` lines 121–165 and 247–256 and upstream
`src/task/DockTask.cpp` lines 171–196 and 506–526 under the engine root.

## Two failed controls

All 36 CLI calls exited zero and wrote 45 poses in total. Two R poses
at rank 1 had a box penalty of 3408994.000. Their printed components
summed to 3408994.630 (`starts`) and 3408996.315 (`raw`), missing the
printed totals by 0.120 and 0.065. Both exceed 0.0021. Nearest binary32
rounding of these sums reproduces the reported totals, consistent with
the 0.25 spacing at this magnitude. This does not prove how the original
binary accumulated the values. No tolerances were relaxed and no rows
excluded. These diagnostic runs used the [known inconsistent receptor
labels](community-tyk2.md). They add no Cartesian proof, screening claim,
timing comparison or recommendation to tune a parameter.

## Reproduction

Use a clean checkout at `ab7b4d9` with Linux x86-64, Python 3.12.2, RDKit
2026.09.3 and PyYAML 6.0.5. Supply the two authorized DMS files and the
[same two binary artifacts](real-scalars.md). The candidate is an isolated
historical binary with a pinned Python host. No new engine was built.
Set `reference`, `native` and `data` to absolute paths and `cpu` to one
available logical CPU. The original run used CPU 22.

```bash
set -euo pipefail
work=$(mktemp -d)
mkdir "$work/host"
git archive f43ccc6 bin/ud2 ud2 | tar -xf - -C "$work/host"
install -D -m 0755 "$native" "$work/host/libexec/dock"
export CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
taskset -c "$cpu" nice -n 18 python3 -B -m pytest -q tests/test_short_search.py
taskset -c "$cpu" nice -n 18 python3 -B -m bench.short_search \
    "$reference" "$work/host" "$data" "$work/short01"
```

Inspect `summary.json` even on exit 1. Each call directory retains
`input.yaml`, `receipt.json`, `console.log` and its SDF. Compare the
anomaly list, per-arm counts, fixed matrix and hashes. Exit 1 alone
does not distinguish the two retained anomalies from other errors.
The original private summary SHA-256 was
`4cc23037b1e7829f38e825cc2ee5c2d863257f627c6bd2560415039ec4c1d20a`.
Paths and logs affect its digest. The seven synthetic tests cover
the schedule, precision, swapped atoms, fixed-pose drift, false
attribution and failed calls. They do not replace the real run.
