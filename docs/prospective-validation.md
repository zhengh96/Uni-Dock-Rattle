# Prospective CPU validation

**Verified Rattle CPU time share for the future candidate is unmeasured.**
This internal design draft claims no confirmation set, final candidate,
sample size, resource allocation or registration. It keeps the existing
zero loss margin. A study plan frozen after inspecting outcomes cannot
be presented as a preregistration.

## Decision and evidence already seen

The question is whether one independently built package can replace the
full upstream CPU engine. Require all five outcomes together.

1. Demonstrate complete interface, configuration, input, output and
   workflow compatibility on an explicit upstream feature inventory.
2. Check scientific specifications, implementation contracts and their
   composition with numerical error bounds, domains and trusted assumptions.
3. Establish correctness by independent checks and no loss in docking,
   physical plausibility and screening under the comparisons below.
4. Establish at least equal CPU performance at that quality on the same
   hardware and budgets.
5. Supply reproducible code, proofs, reviews, build identities, raw
   evidence under appropriate access controls and an acceptance report.

Every gate applies to the same candidate. The following are development
evidence and challenges for the next version.

| Already exposed | What remains to be answered |
| --- | --- |
| Astex CLI pairs, 69 systems | A shared-host CLI elapsed ratio of 1.4946 for `a96d329` coexisted with 23 top-one losses (private record, not included in this release). Recheck all systems, pose counts and slower cases on the release host. |
| CASF2016 replay, 271 systems | A development comparison used three seeds (private record, not included in this release). Preserve overlap with other rosters. |
| PoseBuster release study, 396 systems | On `7b3deb8`, 466 versus 450 top-one hits gave a lower limit of −1.01 percentage points. For a physically valid hit the lower limit was −1.09 (private record, not included in this release). The 308 discordances of the retention study are selected on the outcome. |
| D4 and sigma2 native screen, 818 and 820 inputs | All five primary lower limits were negative for each target on `27c5c4b` (private record, not included in this release). The original job lacks per-result binding. The panels share structures. |
| PPARG benchmark corpus, 7,316 prepared inputs | Preparation, 27 positives and a conflicting identity are known (private record, not included in this release). The synthetic self-comparison of the screening protocol uses its roster. Establish the actual run inventory separately. |
| Fixed poses, [TYK2](../README.md), workflow tests, [profiling panel](verified-share.md) | Retain donor assignment discrepancies, fixture defects, failures, skips and profiling exposure. The fixed-pose and workflow records are private records, not included in this release. None is a new confirmation sample. |

Continue complete-panel regression on this archive. Separately seek a
permitted independent confirmation sample. Before accepting it, document
the sampling frame, experimental reference quality, chronology, use in
development and access by the team. Check complex IDs, alternate crystal
structures, receptor family and pocket similarity, ligand stereochemistry,
scaffold and chemical series against development and across splits. Lock
the tools, similarity cutoffs and transitive grouping before outcomes.
Keep a flow table from raw to eligible to prepared records, with reasons.
Quarantine overlap for a separately reported stress test. If independence
or acquisition cannot be established, report the conditional regression
and leave independent confirmation open. New seeds on exposed structures
only assess seed sensitivity.

## Freeze before the first confirmatory launch

Have an independent reviewer sign off on a dated, immutable private
commit and a manifest. Keep reference structures, outcomes and labels
with the evaluator. Give both engines only prepared inputs and requests.
Use opaque IDs and a permutation independent of activity groups. Keep
the ID map, permutation seed and original ordering with the evaluator.
A public seeded shuffle of a list concatenated by outcome can reveal
classes given group counts. Do not reuse that historical preparation for
confirmation. Record access history. Freeze all of the following.

* The question, scope of inference, sampling units, split, roster hashes,
  exclusion ledger, metadata strata, target weights, endpoints, directions,
  test families, uncertainty algorithm, precision and power checks.
* One candidate tree and staged package, one production upstream build,
  pinned toolchain, observed dependencies, compiler options, proof verdicts,
  executable identities, evaluator sources and runtime environments.
* Exact schedules, starting coordinates, file ordering, crystal mapping,
  seeds, repeat count, attempt policy, CPU assignments, collection order,
  cache policy, limits, monitoring, stop rules and total resource ceiling.
* A tested analysis on synthetic counterexamples and development data.
  Freeze random generators, draw indices or seeds, software versions and
  the code that turns raw files into the complete decision table.

Require direct rejection of corrupted jobs before launch. Swap a job or
seed in both arms, omit the same system from both, duplicate a rank
across files, substitute one of two poses with the same RMSD and inject
a nonfinite score. Check a case at exactly 2 Å, separate nearby-invalid
and distant-valid poses, an inconsistent stereocenter, a tie crossing K
and a shared structure whose labels disagree. Compare weighted resampling
to literal replication on small tables. Require the specified handling
of each case, including fractional tie credit and retention of conflicts.

No confirmation output, label-derived subset, timing or interim quality
may guide these choices. Keep sealed results until both arms finish and
the blind inventory and exclusions have been checked. Log departures,
including evaluator corrections. Preserve the initial analysis. After
unblinding, changed analyses are exploratory and the data are exposed.
A revised candidate needs a new independent confirmation plan and data.

## Common inputs and the meaning of a paired observation

Use the unmodified CPU release from `UNIDOCK_REV` and the official,
checked Rattle package built with `RATTLE_REV` in [versions.env](../versions.env).
No candidate computation may import, link or invoke the reference engine
or fetch precomputed answers. Only the external evaluator may assemble
the fixed-coordinate replays. Use fresh directories and independent launch
records. The build and timing controls of the ablation design (private record, not included in this release) apply throughout.

For each upstream command, configuration branch, file variant, Python
import route and pipeline stage, name an executable positive case, a
failure case where applicable, the expected behavior and the result.
Cover multi-ligand routing, external selection, decomposition, constraints,
relaxation, torsions, search modes and CPU parallelism. Reconcile upstream
test failures with an independent specification. Retain missing fixtures
and untested branches as open items. For every numerical core and its
composition identify units, singularities, domain checks, error
propagation, checked postconditions, wrong implementations that must
fail verification and the matching production instructions.

For the existing benchmark archive (its corpus notes are a private record, not included in this release), retain the published 25 Å redocking
cube, target-specific screening grids and [runner](../bench/run.py)
settings. These include one CPU, fast randomized search, angular hydrogen
bonds, heuristic optimization length, five refinement steps, a rescoring
pool of ten and at most ten output poses, a 1 Å clustering threshold, a 5 kcal/mol energy
window and the torsion library. Use seeds 1234567, 20261219 and 77237 in
order. Verify the exact byte inputs, parsed protocol, initial conformation,
grid, ligand and atom ordering in both arms. Compare request and result
identities by panel, system or target and record ID, seed, mode and repeat.

For independent confirmation, freeze the complete shared seed list in
advance from the engines' validated common seed domain. Use the same
list on every eligible case, including the three historical seeds for
comparability. Precompute additional seeds for a declared seed sensitivity
study, never in response to a loss. An equal seed need not imply equal
random variates, proposals or work completed. Record the effective seed
and settings. Any new roster or seed list needs a tested, independently
versioned evaluator. Keep legacy roster and [three-seed screen checks](../bench/paired_screen.py)
intact.

Separate three comparisons.

* **Same conformation.** Supply identical full-precision coordinates,
  topology, starting geometry, charges, atom types, weights and external
  ranks to both fixed scorers. Exclude activity and reference-pose labels
  from rank generation and from both scorers. Confirm the coordinates actually consumed
  and account for input precision and SDF rounding. Evaluate constituent
  terms, totals, gradients, branch choices and rankings against independent
  specifications. Keep initialization-sensitive failures. Freeze tolerances
  from units, rounding and proofs before testing. Cross-score the frozen
  union of emitted poses separately, retaining source and duplicates.
* **Independent searches.** Start both arms from the same prepared
  conformation. Neither sees a crystal pose or the other's output. Score
  each arm's emitted order. A common-pose replay cannot rescue search.
* **Performance at the observed quality.** Evaluate exactly the outputs
  of the timed invocations. Each system and seed contributes once to
  quality. Repeats measure time and reproducibility. The performance
  ablation protocol (private record, not included in this release) requires repeatability checks before
  collapsing repeats.

## Endpoints and paired changes

Use RMSD v2 (its definition note is a private record, not included in this release), the symmetry-aware heavy-atom root mean
square deviation in the receptor frame without alignment. Remove every
hydrogen including isotopes for this distance. Keep the full molecule for
identity, chemistry and stereo checks. At each of ranks 1, 5 and 10 count
a hit if any available pose up to that rank has RMSD strictly below 2 Å.
Retain the denominator when fewer than k poses exist. Report each
redocking panel separately. Independently check symmetry mappings and
threshold-adjacent cases. The [v2 evaluator](../bench/redock.py) has a
finite map limit. If exhaustiveness cannot be established for a difficult
case, bound the decision independently or flag it as unresolved.

On the complete PoseBuster panel and the corresponding independent
physical validation panel, repeat all 28 checks of the physical pairs study (private record, not included in this release)
from the structures using pinned PoseBusters 0.6.5, configuration and
dependencies. Require strict RMSD, validity on all 27 non-RMSD checks,
and their intersection on **one pose** at each rank. All nine are primary.
Report the package's own 28-check joint outcome separately. Audit the
original ligand, protein, rank, output digest and failure list. A replay
of cached check names alone cannot independently confirm validity.
Protein-only preparations cannot establish consistency with omitted
waters and cofactors.

Retain both-pass, both-fail, gained and lost counts, every discordant ID
and seed, first qualifying rank, per-pose distances, validity failures,
score components, pose counts and statuses. Show per-seed and consistent
all-seed changes, including partial lists and losses with no retained hit.
Compute the candidate minus reference rate as (gains − losses) divided by
all planned pairs. Distinguish a hit already present lower in the output
from an absent hit. Localizing a loss earlier needs a separate matched
trace, with both gains and losses retained.

For screening (protocol note is a private record, not included in this release) use ascending affinity of emitted rank zero
on **all** prepared records. Within each target and seed compute area
under the receiver operating characteristic curve with half credit for
ties, average precision at distinct thresholds and enrichment factors
at 0.5%, 1% and 5%. At fraction f take K = floor(fN). Fractionally fill
the boundary tie and divide expected hits by K times the active fraction.
Report both tie extremes and the legacy alternative denominator. Average
paired metric differences over the frozen seeds. Require each primary
metric on each target and report and gate the equal-target mean. No target
can offset a failure on another. Retain each record's two scores, ranks,
tie blocks and changes in top-K inclusion weight, split by label. Report
pose score and median score per unique nonconflicting isomeric structure
for both fields as sensitivities. List conflicts without altering labels.

## Uncertainty and the decision rule

Keep the existing point estimates, two-sided 95% intervals and one-sided
95% lower limits for direct comparison. A primary scientific difference
must have estimate and lower limit at least zero, with no positive loss
allowance. Use unrounded values. A lower limit below zero leaves no-loss
unestablished even if the point estimate is positive. A negative point
estimate is a measured regression. Report both. Absence of a significant
difference does not establish noninferiority.

1. For the historical panel protocol, resample whole systems with all
   paired seeds and endpoints together. Reproduce the [integer hit-count
   convolution](../bench/paired.py) with an independent integer quantile
   check. Keep overlapping panels separate. For screening use the existing
   10,000 paired draws with NumPy PCG64 seed 941021, stratified by target
   membership and label sets. Each canonical isomeric structure receives
   one multiplicity across records, targets, arms and seeds. Recompute
   cutoffs, ties and metrics on every draw, using the empirical inverse
   cumulative distribution at 2.5%, 5% and 97.5%. These are marginal
   intervals conditional on preparation, targets and seeds.
2. For confirmation define an independent block before sampling. Keep
   related redocking systems together by receptor or pocket family and
   related ligands. Preserve every record's original weight when a block
   is drawn. For screening, resample complete chemical series jointly across
   targets within the frozen design strata. Assign strata at block level.
   A chemical series must never be split across label-specific strata.
   Keep duplicates, conflicts, seeds and both arms together.
   Use a common draw for dependent endpoints.
   Report the number, size distribution and effective number of blocks.
   If conditioning on a target collection, limit the claim to it. A
   population claim about new targets needs an independent sample of
   target families with complete panels and a target-family analysis.
   A claim over random seeds also needs independent seed draws and
   crossed resampling of common seeds and blocks. Three fixed seeds give
   no such guarantee.
3. Freeze a table of all primary quality and timing contrasts and its
   size M. Every marginal gate must pass for the global replacement decision.
   That conjunction alone does not supply simultaneous statements about
   individual endpoints. For the latter, reserve 0.049
   family error for inference and 0.001 for Monte Carlo uncertainty.
   Use paired percentile lower bounds at p = 0.049/M, including each mode,
   target and clock. For this proposed confirmation require
   these bounds to clear the same thresholds. Dependence between endpoints
   does not invalidate the union bound. Simultaneous coverage still
   depends on valid individual intervals. Keep diagnostics outside the
   decision family and identify them as exploratory.
4. Before freezing, calibrate paired block intervals on independent
   simulations and exposed pilot data. Include a zero-effect boundary,
   single-endpoint harm, shared series, sparse positives, ties, imperfect
   seed correlation, highly unequal blocks and slow cases. For the new
   simultaneous bootstrap use B ≥ ceil(200 / p) prespecified independent
   draws or exact enumeration. For simulation use the j-th smallest
   statistic, with j the largest positive integer satisfying
   Pr[Binomial(B,p) < j] ≤ 0.001/M. This bounds the probability of using
   an estimate above the bootstrap p-quantile even with ties. Report j,
   the empirical p-quantile and any decision sensitive to the simulation.
   The historical 10,000-draw report remains unchanged.
   Exact empirical enumeration removes simulation error only. An
   uncalibrated or degenerate interval, a tail unresolved at the decision
   boundary, too few independent units, a missing class, K = 0 or an
   unscorable draw leaves confirmation open. Never redraw until success.
5. Size the study for joint power at agreed, plausible **positive**
   improvements and for reliable detection of degradation. As a first
   check for equal-weight independent blocks, a paired block standard
   deviation s and anticipated gain d give approximately
   n = ((z[1−p] + z[1−β]) s / d)² blocks for one endpoint, where z is a
   standard normal quantile and 1−β is the planned power.
   Simulate the actual weighted design and full pass rule before fixing
   n, β, seeds and resources. At true equality there is no high-power
   statistical demonstration of a positive lower bound. More repeats
   cannot create independent targets. If a feasible design lacks power,
   record that limitation and leave the decision open.

## Failures, stopping and reproducibility

* Compare the full sorted inventory against the frozen plan before scoring.
  Retain all attempts, raw logs, hashes, stage and cause. Missing,
  malformed, repeated or exchanged records, unknown physical checks,
  invalid coordinates or graphs, identity changes, unexplained program
  failures and timeouts prevent a complete pass. In the redocking
  accounting show evaluable errors as misses and a separate conservative
  bound assigning unresolved candidate trials failure and unresolved
  reference trials success. Never treat a missing screen negative as
  last-ranked or analyze the common survivors as a complete panel.
* Keep wall-clock warnings, censoring, termination reasons and actual
  work counts. A warning alone cannot establish truncation. Investigate
  separately with matched diagnostics. Do not improve a ratio by
  discarding slow, incomplete or failed cases.
* Stop at the fixed roster and repeat count. No interim win, sample
  extension, seed substitution, target removal or selection among builds.
  Halt on compromised identity, unsafe resource use, contamination or
  the frozen resource ceiling. Preserve partial data and report no pass.
  Any permitted recovery must be specified before launch, mechanically
  triggered by a documented infrastructure fault and applied to the
  complete affected paired block. Retain the first attempt and its cost.
* Rebuild independently and verify manifests, native verdict, rejected
  counterexamples, raw molecular outputs, per-pair changes and aggregate
  statistics. Give an authorized reviewer the exact commands, lockfiles,
  environment, resource ledger and controlled data access instructions.
  Record unresolved discrepancies and both reviewers' conclusions. Keep
  all study artifacts internal. No external submission or data release
  is part of this protocol.
