# Maintaining Uni-Dock-Rattle

Use the laptop for lightweight editing, inspection, Git and remote job
control. Run builds, integration tests, proofs, docking and benchmarks on
the development hosts or CI. Keep outputs from interrupted runs separate
from completed trials. Record architecture and compare times on one host.

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the active task before making changes.
The acceptance target remains an independent Rattle-built replacement for the full
CPU engine. Preserve the pinned upstream inputs, predeclared experiments and
negative results. A development build cannot satisfy release acceptance.

Before experiments follow the [research protocol](docs/research-protocol.md).
At each handoff identify protocol revision, data exposure and amendments,
evidence references or a note that restricted evidence is unavailable,
adverse outcomes, unresolved assumptions and independent review. Report
verified CPU samples and algorithm obligations separately. Never backdate a
plan or classify a reused panel as blind.

1. Inspect the branch, working tree, open PRs and continuing experiments. Keep
   work that belongs to other branches intact. Use a sibling worktree when tasks
   could overlap. Each tree needs its own output and cache directories.
2. Start a short-lived branch for each independent feature, fix, proof, experiment
   or performance improvement. Reproduce a defect or specify a new behavior in
   a failing test before implementing. Record retrospective coverage honestly.
3. Check the complete change, include scientific and proof evidence where
   applicable, and commit each independently testable step. Open a PR promptly
   against the intended base. Verify the destination repository and branch
   before pushing. Never force-push, rewrite shared history or publish
   restricted data.
4. Run the relevant CI commands. Preserve any failed or regressed result. A
   timeout, an unavailable toolchain or an unrun check stays outstanding.
5. At handoff record exact refs and PRs, dirty paths, tests and unresolved
   evidence, running jobs with their input revisions, and the next test to run.
   Keep machine-specific paths and logs out of published summaries.
6. Report both engineering progress and scientific results. Separate empirical
   checks, mathematical statements, compilation evidence and acceptance claims.
   Never call the reference from candidate code or bypass proof obligations.
7. Integrate reviewed changes promptly. Merge reviewed PRs into main after code
   review and integration testing. Check repository rules and required
   approvals. Test the actual candidate tree on current main, record the
   review and results, merge with ancestry intact and verify the merged tree.
   Recheck downstream PR bases and any newly exposed conflicts. Never bypass
   protection or treat CI as an independent review.
8. Report verified Rattle CPU time share first, or state unmeasured.
   Follow the [executable coverage protocol](docs/verified-share.md)
   at review, handoff and acceptance. Prioritize the verified path of
   actual docking workloads. Never count test adapters or stand-alone
   proofs as executions.
9. Report [algorithm verification](docs/cartesian-objective.md) separately.
   Prioritize the full Cartesian objective and gradient, including enumeration,
   error propagation and counterexamples, before downstream solver stages.
   Preserve unmet obligations, build evidence and all five release gates.

## Research skills

Use the relevant entry in `.agents/skills/` for each research task and
give independent reviewers the same paths. If discovery is unavailable,
read the corresponding SKILL.md directly. Run tools from the engine root.

- Before seeing new outcomes use scientific-research-design. Pin the plan
  digest in a reviewed record. Preserve prior exposure and negative results.
- For contracts and loops use rattle and antt from the pinned upstream
  revision in versions.env. Their internal paths are relative to the Rattle
  checkout. Both skills and references are vendored unchanged under Apache
  2.0. See .agents/LICENSE, .agents/NOTICE and .agents/upstream.lock.
- For implementation claims use rattle-scientific-verification. Report the
  CPU sample fraction separately from algorithm obligations. Ask a fresh
  reviewer to use proof-adversarial-review with the independent specification.
- For paired redocking records use scientific-experiment-provenance. Keep
  restricted data out of Git. Retain original manifests and independent digests.

Run `python3 -m scripts.research skills` and
`python3 -m pytest -q tests/test_skill_discovery.py` after changes.
The proofs gate checks its fresh report against the local sources and
mutation set. Historical evidence is evaluated at its own revision.
