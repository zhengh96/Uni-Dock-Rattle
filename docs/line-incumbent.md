# Preserving a projected BFGS step across a failed retry

Verified Rattle CPU time share is unmeasured. This is a synthetic
development check at `4dd4e122` (LINEINCUMBENT01). No algorithm changes,
molecular observations or timing comparisons enter this result.

## Scope of the theorem

[Workspace::projected](../physics/src/minimize.rs) with finite
`max_step` is used in the optional Cartesian branch of
[Field::relax](../physics/src/forcefield.rs). Unlike the
[unbounded 16-slot case](line-trial.md), the bounded loop allows 24
attempts. Exhausting these after at least one accepted step resets the
inverse Hessian and permits another 24 attempts. A success clears the
retry flag. The most recent accepted position, gradient and energy
must survive both failures, even if the scratch arrays have changed.

[LineIncumbent](../roundoff/src/LineIncumbent.antt) starts at a line
with the retry flag clear. A plan supplies direction and initial step
size after the cap, a projection and a reply per slot. Each raw point
is recomputed from the incumbent with the halved binary64 step size.
The feasibility flag can veto a favorable reply. The displacement,
prediction and coordinate check use the projected point. The slot
index distinguishes attempts even when halving gives the same word.
Replies for unvisited or vetoed points are placeholders.

* `budget` counts 24 slots in one schedule. `splice` proves that resuming
  from the actual first scan result agrees with scanning a single list
  prepared from the original state. This holds for any continuation
  depending on the returned state.
* `certified` applies `LineTrial.ordered` to that list. Under a finite
  incumbent energy and the reached Armijo call contracts, the first
  eligible projected trial wins with a finite squared norm and strict
  decrease in the stored energy. If none qualifies, the state survives.
* `unchanged` gives state equality on exhaustion. `retained` composes
  an acceptance and a later double exhaustion from its result. The
  result preserves the winner's position, gradient and energy exactly.
* `witness` separates zero prior steps from positive prior steps. A
  projection vetoes the first line even with favorable replies. With
  retry enabled the second projection replaces a raw −1 by −½.
  `reset_hit` supplies the live contracts and first-hit outcome without
  premises for this reset case.

The proof models decisions. It needs matching dimensions, the actual
projection and reply words, the binary64 operation order and the
supplied directions and capped step sizes. It assumes the outer loop
reaches the modeled lines. It does not establish the caller's direction,
reset scale, retry flag or alias discipline, callback counts or side
effects, force-field feasibility, physical energy descent or convergence.
No source-to-machine correspondence is claimed for the loop.

## Development probe

[Three scripts](../tests/test_line_incumbent.py) run the repository
workspace through rustc with the extracted scalar bodies and controlled
callbacks. They compare the incumbent, gradient and raw position before
every projection, every visited coordinate and the final return fields.
All three terminate with `LineSearch`. Counts include the initial evaluation.

| Mode | Projection calls | Evaluations | Accepted steps | Final x | Energy | Norm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial exhaustion | 24 | 17 | 0 | −0 | 4 | 1 |
| One success then double exhaustion | 49 | 34 | 1 | −1/16 | 3 | 1/2 |
| Success during retry then double exhaustion | 97 | 66 | 2 | −1/8 | 2 | 1/4 |

The one-dimensional secant gives H = s/y at the two commits, while
reset uses the initial H = 0.05. The scripts distinguish both directions.
They exercise projection vetoes, zero displacement, missing or nonfinite
energies, uphill moves and an infinite trial gradient. These are scripted
responses with no common smooth objective assumed. Host checks were
retrospective. The initial registration check failed on the absent
module. The original final Linux checks, which also included the private skill-integrity tests, passed 45 tests.

Seven single edits in disposable copies of `physics/src/minimize.rs`
all compiled and terminated normally. A difference in the recorded
words or event sequence detected each edit.

| Edit | Modes differing, numbered from 0 |
| --- | --- |
| Permit retry at zero prior steps | 0 |
| Keep the retry flag set after success | 2 |
| Use 23 bounded slots | 0, 1, 2 |
| Omit the inverse Hessian reset before retry | 1, 2 |
| Copy the rejected position into x before halving | 0, 1, 2 |
| Ignore feasibility | 0, 1, 2 |
| Copy the rejected gradient before halving | 0, 1, 2 |

## Recheck

In the pinned Linux development environment, from the engine root,
run the following with the absolute release checker path in `ANTT`.

```sh
python3 -m scripts.research skills
python3 -m pytest -q tests/test_line_incumbent.py tests/test_line_trial.py \
  tests/test_proof_sites.py tests/test_proof_diagnostics.py tests/test_skill_discovery.py
work=$(mktemp -d "$PWD/.incumbent-XXXXXXXX")
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
for m in Cap Optimization LineTrial LineIncumbent
do
  cp "roundoff/src/$m.antt" "$work/src/"
  printf 'pub mod %s\n' "$m" >> "$work/src/Lib.antt"
done
(cd "$work" && "$ANTT" report --declared --no-cache -j 1 src > report.json)
```

The focused uncached report accepted 19 declarations in the new module
and 99 across the four selected modules. All 183 modules including
imports were checked, with only the `nat` extension and no assumptions
or holes. For each of the six `DockRoundoff.LineIncumbent.*` entries in
[proof_audit](../scripts/proof_audit.py), replace its unique fragment
in a fresh focused copy and repeat the report. Require exit 1,
`rejected:user` and direct `TypeMismatch` at the named declaration with
no unadmitted dependency. All six met this criterion. This tests the
sensitivity of the existing proofs, with no claim that every changed
proposition is false. Full-project integration and a native Rattle
execution check remain open.
