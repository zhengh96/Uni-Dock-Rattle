# Uni-Dock-Rattle development and review

Send changes as pull requests to the repository you cloned. Check the
remote before every push. Older frozen protocols cite commit IDs and PR
numbers of the project's earlier private development. Those identifiers
are provenance records and are not links into this repository.

Track [verified Rattle CPU time share](docs/verified-share.md) on the
fixed docking panel in every handoff and acceptance report. Changes to
the kernel, compiler or build invalidate prior binary attribution.

Review the [scientific obligations](docs/cartesian-objective.md) separately.
Record the applicable rows, assumptions, evidence and unresolved cases in
every handoff and acceptance review. Keep the ordered Cartesian calculation
first, then projection, optimization, search, clustering, rescoring and output.
A higher instruction share alone cannot establish a scientific property.

## Working on one change

Use GitHub Flow. Start from the latest reviewed `main` and keep the branch
small enough to review as one change. Names start with `feat/`, `fix/`,
`proof/`, `perf/`, `experiment/`, `ci/` or `docs/`. A dependent change can
start from an open topic branch. Name its base PR and restrict review to the
incremental diff. Keep independent topics separate. Avoid long-lived integration
branches. A baseline ledger outside this release preserves earlier work.

```sh
git status --short --branch
git worktree list
git remote -v
git fetch origin main
git worktree add -b fix/example ../example origin/main
```

The sibling layout keeps the pinned upstream and toolchain paths usable. Isolate
build directories, proof caches, staged packages and evaluation outputs. Never
replace a running experiment's script, package, configuration or inputs. Keep a
manifest for long runs with start time, binary and package digests, data identity,
seed, resource limits, completion status and evaluation program. Check those
identities before resuming. Preserve old results if the protocol changes.

## Test-driven changes

State the requirement, observable result and scope first. Write the smallest
test that distinguishes the desired result. Run it and check that it fails for
the intended reason. Reproduce defects on a pinned base. Then implement the
smallest complete fix, rerun the test and exercise nearby failure paths before
refactoring. Record commands and results in the PR. Explicitly label tests added
after an existing implementation. Keep failing counterexamples as regressions.

For numerical changes, write an independent mathematical target with units,
input domain, branch conventions, singularities and an absolute or relative
error bound. Test a wrong sign, lost term or weakened condition. Include the
machine-checked statement, its dependencies, an independent numerical check,
and real input regressions. State which program operations the proof covers,
the trusted components and all remaining links. Reject holes, added assumptions,
unproved compiler modes, reference calls from the candidate and silent fallback.

For a scientific or optimization experiment, select the dataset split, seeds,
metrics, statistical comparison and stopping criterion before inspecting the
outcome. Keep all denominators, failures and regressions. Compare speed with
the same hardware, thread count, inputs, budgets and comparable scientific
quality. Record CPU time, elapsed time, contention and repeated trials.
Do not use tuning results to certify performance on a held-out set.

## Checks and evidence

The [community workflow](.github/workflows/community.yml) checks Markdown
links, build recipes and packaging on GitHub-hosted Linux runners for
public pushes to main and pull requests. Run the
development and proof checks below on your own Linux host. They need the
full toolchain and hours of CPU.
Use Python 3.12 and the virtual environment from the README. For development
use the pinned nightly in the Rattle checkout. Set the executable search path
for the staged launcher's Python interpreter as well as the parent process.

| Check | Required evidence |
| --- | --- |
| `scripts/ci.sh development` | Build shared Rust modules, run Python and Rust tests, exercise numerical probes and both dispatcher routes, check the TYK2 fixture |
| `scripts/ci.sh proofs` | Build AnTT from the pinned toolchain, verify all modules without cache and require each mutation to fail at its intended theorem |
| `scripts/ci.sh rattle` | After the compiler bootstrap, build all four verified targets, run probes and retest the staged Rattle binary |
| Separate scientific runs | Corpus, fixed poses, redocking, screening and paired timing studies with immutable reports, kept outside this release |

Record the exact tree, commands, log hashes and proof inputs of each
local run in the PR. A check that was not run stays outstanding. Always
honor required checks, branch protection and approvals. Do not
send credentials, private data or machine caches to hosted jobs. Large datasets
and acceptance timings stay in controlled compute environments. Store durable
checksums, protocols and results with the reviewed code.

## Commits and review

Before committing, inspect staged files and run `git diff --cached --check`.
Use a short imperative title. For consequential changes explain the reason,
decision, verification and remaining risks in the body. Keep generated reports
with the version they evaluate. Exclude raw datasets, tokens, local paths,
toolchain builds, machine logs and unrelated changes.

Verify that the destination is the intended public repository before
pushing. Push only the intended branch and open a PR as soon as it is
reviewable. Link the milestone. Use a draft while evidence is missing. The
reviewer checks scientific tradeoffs, reproducibility and proof boundaries
against the actual diff, including negative tests and lost cases. Review
changes in new commits. Maintainers merge reviewed PRs into main once
integration tests pass. Never change protection, the default branch,
visibility or collaborators to work around missing permissions.

### Integration

Review dependencies first. Compare exact PR heads with their intended bases,
review the code and tests independently, and record findings and fixes.
Prepare an isolated merge on the latest main. Run the applicable CI gates
and targeted regression checks on that combined tree. For unchanged proof
inputs, verify their identity against a successful no-cache proof check.
Re-run all affected proofs after any change in their sources or dependencies.
Keep failed experiments as evidence without making them production defaults.

Confirm current main and head SHAs, required reviews, branch rules and
status checks immediately before merging. Use a normal merge commit and
keep branch history. Verify the resulting tree, CI and dependent PR bases.
Retarget children after their parent lands and retest changes. Integrate
passing PRs in small batches. If a PR is blocked, document the concrete
issue and continue independent reviews. Record the merge, checks, remaining
risks and active experiments at handoff.

## Research records

Follow the [study design](docs/research-protocol.md). Before viewing new
outcomes, record competing explanations, membership, licenses and exposure,
units, endpoints, freeze revision, failure rules, thresholds, statistical
analysis, resources and stopping rule. Keep exploratory and confirmatory
work distinct. For each run preserve inputs, traces, outputs, failed trials,
software, build, host and command records in a restricted archive. Independently
pin and verify its digest. Link each claim to a reproducible analysis and
include a negative control. Report verified CPU sample share, algorithm
assurance, quality, performance and workflow compatibility separately.
A second evaluator should reconstruct results on a clean environment and
look for contradicting examples. Log evidence gaps and unresolved challenges.

## Milestones and release

Use the development preview checklist (private record, not included in this release) for
clean installation, evidence review and distribution controls.

The milestones track a repeatable development baseline, verified executables
and full scientific/performance acceptance. Annotated tags `vX.Y.Z-dev.N`
describe tested development snapshots. Use `vX.Y.Z-rc.N` for a candidate with
a verified build and an explicit list of outstanding acceptance work. A
production tag requires review and all five acceptance criteria. Never move
a published tag. Attach source, build and dependency pins, executable digests,
proof and rejection reports, reproducible test commands, dataset and evaluation
manifests, complete comparisons and unresolved limitations to release evidence.
Do not redistribute data beyond its license.
