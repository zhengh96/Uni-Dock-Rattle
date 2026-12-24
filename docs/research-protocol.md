# Can a verified docking program preserve quality and throughput?

## Study UDR-R1 · design revision 1 · 2026-12-20

The object of study is one independent Rattle implementation of the
[pinned CPU engine](../versions.env). Can AI-assisted development deliver
independently checkable evidence from real equations through bounded
arithmetic and implementation contracts to the running program, while
preserving the scientific decisions and performance of the original?
The five release criteria are conjunctive. This protocol records design
decisions from this revision forward. No independent confirmation has
run. There is no claim of priority, autonomy or a causal gain from AI.

### Questions and tests

| ID | Hypothesis and rival explanation | Experiment and decision | Evidence to retain |
| --- | --- | --- | --- |
| R1 | The accelerated Cartesian traversal visits precisely the required interactions. Static preparation, rounded cutoffs or repeated indices might change membership. | Compare the ordered native trace to an original-index exhaustive oracle on identical words. Require exact order and multiplicity under each option, including fallback and exclusions. Any difference falsifies equivalence. Prove coverage for all in-domain inputs. | Raw masks, lists, topology, parameters, exact distance comparisons, trace digest, witness and minimized input. |
| R2 | Energy, gradient and write destinations implement the stated model. Compensating term errors may hide in totals. | Compare terms at identical geometries to independent exact or high precision references and their enclosures. Require the selected nonsmooth convention, every local and composed bound, and the actual return contract. One in-domain escape fails the claim. | Unrounded operands, branches, before and after states, aliases, proof reports and rejected changes. |
| R3 | An optimization preserves pose decisions within certified errors. Near ties, discontinuities or divergent sampling may change ranks. | First compare a frozen pose list. Check every disjoint interval ordering. Then compare matched search traces through the first divergent branch and both independent final outputs. Report unresolved overlaps and actual flips. Any flip refutes a claim of exact decision equivalence. | Intervals, first divergence, random draws, acceptance, clustering, scores, tie rule and pose IDs. |
| R4 | One candidate loses no scientific quality. A changed evaluator or search budget could explain an apparent gain. | Run [paired validation](prospective-validation.md) with independent searches. Require the zero-loss point and lower-bound gates on every prespecified primary endpoint and operating point. Evaluate accuracy and validity jointly on the same pose. | Complete per-system and per-target results, paired gains and losses, failures, assessments and intervals. |
| R5 | The candidate meets or exceeds CPU performance at that quality. Censoring, hardware or a different algorithm may explain the ratio. | Run the ablation and timing design (private record, not included in this release). Require at least parity in both clocks on the actual qualified outputs. | Randomization, per-attempt counters, executed work, thermal and load records, clock logs, binary hashes and output digests. |
| R6 | Another evaluator can reproduce the chain. A shared cache or unrecorded transform might be essential. | From a separately provisioned environment, rebuild from pins, recheck proofs and negative controls, verify the receipts and regenerate claims. Freeze equality rules beforehand and record every mismatch. | Environment and toolchain manifests, cold logs, comparisons, reproducer identity and dissent. |

A fixed-geometry disagreement may reflect preparation, model conventions,
rounding or an implementation defect. Reconcile units and parameter maps,
then localize the first term outside the declared interval. Agreement on
that pose says nothing about whether search can produce it. A pose in a
pre-ranking pool but absent from the output motivates retention, clustering
and rescoring controls. Absence from a finite trace alone cannot establish
a mechanistic explanation. Poor predictions under a correctly implemented
model remain scientific losses.

### Numerical target and execution evidence

Start at `Search::cartesian`. For each retained ligand site charge the
applicable box penalty and exactly the selected receptor interactions.
After the last receptor row, if an inner box exists and at least one
site has nonzero kind, charge its centroid wall and distribute the gradient
equally to these sites. Then traverse ordered intramolecular pairs.
Accumulate the bias return even when disabled (+0), then apply enabled
ring and torsion strain terms. Include both Gaussians, repulsion,
hydrophobic, hydrogen bond, aromatic, directional, electrostatic and
restraint contributions in the phases and configurations where they apply. Specify each unit, input interpretation, ordered recurrence,
cutoff tie, exclusion, degeneracy, derivative or subgradient, failure and
fallback. Compare the exact stored-coordinate definition to ideal geometry
separately. A bound at a rounded distance needs a perturbation argument.
Keep representability, exponential error, underflow, overflow, exceptional
words and outside-domain behavior explicit.

The [ordered energy result](cartesian-energy.md) assumes a typed trace on
prepared pairs. It leaves construction and host execution open. Track the
22 named properties in the Cartesian matrix, `docs/cartesian-objective.md` at its reviewed private commit `9501457`.
Record domain, spec, mathematical proof, implementation contract, composition,
native evidence and missing links for each. The first 16 concern this
objective. Continue through conformation and projection, BFGS, stochastic
search, clustering, rescoring and ranked output. Prioritize errors with
scientific consequences, even on cheap paths. No average over rows.

For minimization, if score enclosures are [a−e,a+e] and [b−f,b+f], then
a+e < b−f certifies the first pose scores lower for that comparison. Equality
or overlap gives no decision guarantee. Check the actual comparison key
including normalization and tie policy. This test does not cover altered
coordinates, missing poses or a different trajectory. Record the denominator
of all comparisons, certified ones, overlaps and observed reversals.

Separately report [verified CPU sample share](verified-share.md) on a
fixed binary. The historical `0ffef7d` Astex capture assigns 8,563 of
22,298 events, leaving 13,735 ambiguous. New builds remain unmeasured until
a fresh mapping and replay. Track untrusted host transitions, manual address
classification, checker extensions, compiler, execution environment and
diagnostic instrumentation. Keep GPU validation separate.

### Exposure, registration and review

The historical exposure inventory (private record, not included in this release) distinguishes exploratory
development from retrospective reanalysis. Its rows overlap. None of these
panels qualifies as a new blind sample. The [prospective design](prospective-validation.md)
defines future controls. Before any confirmatory launch, independently review
the split, exposure and power, then freeze all parameters and the analysis in
a dated private commit with the input manifest and a separately held digest.
Reserve outcomes with an evaluator independent of candidate selection.
Record amendments in order. If outcomes were inspected or used to change the
protocol, keep the original result and mark subsequent work exploratory until
a fresh confirmation. A new seed cannot restore blindness.

The reviewer must compare the declared exposure list against actual
access logs, check the frozen timestamp and recompute the digests of
the inputs and analysis code. The `scripts.research plan` check cannot
detect omitted exposures or authenticate timing. A complete `pairs`
table establishes pairing for its declared endpoint. The same-pose
joint endpoint, unresolved cases, multiplicity and performance each
require the prespecified analysis and independent review.

The historical comparisons are reconstructed from approved private
collections with a replay reader that is kept with those collections.

The first restricted archive index, UDR-R1 (private record, not included in this release),
records retrospective collections. Its times are capture times on the
collector clock. Each SHA-256 covers the exact bytes of SHA256SUMS,
which binds the archive, filename lists, file digests and readback counts.
Collections overlap and can group multiple historical attempts. The
separate access-controlled inventory records locations and copy status.
Do not treat a listed package as evidence that every historical field exists.

Use one private experiment ID per attempt. Retain raw and processed data
including failures, partial outputs, reruns and adverse discoveries.
Record source and license, roster and hashes, plan and exposures, Git trees
and differences, actual tools and binaries, flags, environment, hardware,
commands, clocks, resource use, outputs and exit statuses. Link claims and
plots to input hashes, analysis code and reproducible commands. Do not
publish restricted data, host details, credentials or raw logs. Copies on
two mounts of a shared volume count once. Retain an independently checked
copy where permitted. A checksum detects a change against an independent
reference. It cannot prove a date, rights, completeness or a correct run.

For a defect, preserve the original input, smallest counterexample, independent
criterion, affected versions, pre-fix failure, post-fix result, adverse effects
and an intentional wrong implementation. Require a direct refusal for the
intended reason. For example, an old anchor sign change failed because the
addition operator was out of scope. That record cannot demonstrate sensitivity
to the sign. Keep the diagnostic and challenge the corrected expression.
A reviewer should try a constant implementation, empty input, duplicate last
pair, signed zero, boundary tie and a changed reporting denominator.

Record human choices, interventions and reviews, model and tool versions when
available, failed attempts, elapsed and compute cost and missing information.
Attributing productivity to AI would require a controlled comparison on
matched tasks with the same review standard. Extrapolation to molecular
dynamics or free-energy calculations is a research hypothesis only.

### Related work and scope of novelty

Targeted search on 2026-12-20 covered formal molecular energy computation,
floating-point program verification, cross-engine agreement, pose validity,
docking acceleration and screening bias. We selected work that constrains a
specific measurement or proof claim. This is a starting review. Before any
novelty claim, repeat the search, follow citations in both directions, log
inclusions and exclusions and check recent code and preprints independently.

* [LeanLJ](https://doi.org/10.1080/00268976.2025.2539421) connects a formal
  description of periodic Lennard-Jones calculations with executable code
  and benchmark comparisons, as described in the [preprint](https://arxiv.org/abs/2505.09095).
  Our question extends to prepared topology, piecewise scoring, optimization
  and rankings. Compare the exact guarantees at the floating-point boundary.
* The [verified harmonic oscillator implementation](https://www.cs.princeton.edu/~appel/papers/VerifiedODE.pdf)
  separates program correctness from numerical accuracy. Track both through
  each state transition, including the effects of finite precision.
* [SAMPL5 cross-engine analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC5581938/)
  motivates same-coordinate, component-level checks and explicit precision
  and convention controls. It supplies no tolerance for docking.
* [PoseBusters](https://doi.org/10.1039/D3SC04185A) motivates same-pose chemical
  and geometric validity alongside accuracy. [LIT-PCBA](https://pubmed.ncbi.nlm.nih.gov/32282202/)
  motivates checking label construction, series bias and independent targets.
  Neither citation constitutes a new evaluation here.
* [Uni-Dock](https://pubmed.ncbi.nlm.nih.gov/37125970/) describes GPU acceleration.
  It cannot supply the same-hardware CPU comparator for this study.
