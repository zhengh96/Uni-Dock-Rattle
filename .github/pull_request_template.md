## Goal and scope

Link the issue, milestone and dependent PRs. Explain the observable result and
why this implementation meets it.

## Verification

Give verified Rattle CPU time share or state unmeasured. Identify the
sampled binary, workload, credited leaf ranges, all-thread denominator
and unknown samples. Distinguish the mathematical result from verified
implementation, compilation and exercised paths.

- [ ] Identify the failing test on the base or mark retrospective coverage.
- [ ] Give the commands, exact revisions, CI links and results.
- [ ] List unrun checks, regressions, changed defaults and failure behavior.

## Scientific and numerical evidence

Identify affected [algorithm properties](../docs/cartesian-objective.md).
Separate mathematical specification, proof, implementation contract,
composition, native execution and gaps. Include unmeasured items.

State the reference calculation, proof domain, error bounds, trust assumptions
and negative tests. Include datasets, seeds, denominators, paired improvements
and regressions. For timings give hardware, threads and comparable quality.
Explain which sections do not apply and why.

State the study or defect ID, protocol revision, data exposure and evidence
class. Include any amendments, failed trials and counterexamples. Identify
the affected scientific obligations separately from CPU coverage. Link
public evidence records, analysis revision and independent review. If the
supporting evidence is restricted, say so and describe how the claim can be
reviewed without exposing it. Keep restricted material outside the PR.

## Review and reproduction

Link reports and reproduction commands. Identify risks, compatibility impact
and the specific questions for the reviewer. Leave missing evidence visible.
