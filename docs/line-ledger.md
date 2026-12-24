# Checking a native line-search transcript

Verified Rattle CPU time share is unmeasured here. These are retrospective
checks of nine previously exposed, synthetic scalar scripts from
[LINETRIAL01 and LINETRIAL02](line-trial-native.md). They exercise the
real unbounded minimizer with a scripted evaluator. They give no docking
accuracy, timing, convergence or Hessian-update result.

## What the certificate checks

The [driver](../bench/line_trial.rt) reports each evaluated coordinate
and one final record. The signed gradient and energy at each callback
come from its request in callback order. The [generator](../bench/line_ledger.py)
requires the exact packet for each [fixed case](../tests/test_line_trial.py)
and checks all stdout bytes against the independent expected visits,
final coordinate, energy, norm, counts and stop reason. It uses the
observed coordinate words and the corresponding scripted responses
to construct a separate AnTT event list. The initial evaluation supplies
the incumbent and is excluded from the trial list.

[LineLedger](../roundoff/src/LineLedger.antt) projects the
[LineTrial](line-trial.md) schedule onto evaluator calls. A rounded
zero displacement consumes an attempt without a callback. A callback
returning `None` contributes an event. Its zero energy and gradient are
unused placeholders. No event follows admission within that line.
`discarded` retains the full incumbent on rejection. `aligned` proves
that replay using the specified acceptance test yields the same state
and success bit as scanning the schedule with the live call contracts.

Each generated `*_checked` establishes a finite initial energy, contracts
at reached slots, exact event-list equality and equality of the replayed
and specified endpoint states. `*_outcome` applies `certify` to obtain
either the first eligible trial with strict descent in stored energy or
the unchanged state after exhaustion. The second line of `after` starts
at the first line's result. `*_norm` also checks the final square root.
These declarations take no hypotheses. They use binary64 words, including
negative zero and exceptional replies.

The scalar scripts use zero tolerance and start with an identity inverse
Hessian. The only continuation has an unchanged gradient, so the
[host](../physics/src/minimize.rs) skips the update at zero curvature.
The generator rejects any continuation requiring a changed gradient.
The plan uses the incumbent gradient as direction in this restricted
setting. The host's direction calculation, script-to-byte mapping, stop
reason, counts and control flow remain external to the proof.

The log omits skipped attempts, the actual Armijo return bit, temporary
writes and the signed final gradient. Slots and decisions are reconstructed
and checked against the specification. An invisible bad write followed by
restoration could escape. For a concrete ambiguity, replace the final
gradient of `norm` from −2 to +2. Both requests gave identical native
stdout with SHA-256
`df49de1de2b2b077aba5490f38e1a83968ee96d35b14ecd4566a6e97e55660cd`.
This is why the signed response is bound through the request. Likewise
the one evaluation in `unevaluated` alone cannot distinguish 15 from
16 attempts. The separate `last` case needs the sixteenth slot.

## Reproduction

Use an isolated checkout of `9eb4828d` with the pinned toolchain as its
sibling, the project test dependencies and an executable temporary
directory on Linux. Supply the absolute release checker path as `ANTT`
and the retained diagnostic as `PROBE`. The CLI verifies
the diagnostic SHA-256 before executing a private copy. Another build
needs separate source and binary qualification. This procedure uses
the retained image and does not recompile it.

The image is the [8fdfb34f build](line-trial-native.md). That build
copied `bench/line_trial.rt` over `enum_probe/src/main.rt` only in a
disposable checkout, and reused separately checked physics dependencies.
The source comparison below checks that both the original enumeration
tree and that replacement file still match the baseline. They matched
at `9eb4828d`. The first command after `set -eu` requires the corresponding
local Git history.

```sh
set -eu
git diff --exit-code 8fdfb34f -- kernel gaussian physics enum_probe bench/line_trial.rt
python3 -m pytest -q tests/test_line_ledger.py tests/test_line_trial.py
work=$(mktemp -d "$PWD/.ledger-XXXXXXXX")
pin=84796ee77491efa70e82c88b6979015801f4e90d56141e6f9e2cdd30e1c01ec7
python3 -m bench.line_ledger capture "$PROBE" "$work/native"
python3 -m bench.line_ledger verify "$work/native" "$pin"
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
for m in Cap Optimization LineTrial LineLedger
do
  cp "roundoff/src/$m.antt" "$work/src/"
  printf 'pub mod %s\n' "$m" >> "$work/src/Lib.antt"
done
cp "$work/native/LineReceipts.antt" "$work/src/"
printf 'pub mod LineReceipts\n' >> "$work/src/Lib.antt"
(cd "$work" && "$ANTT" report --declared --no-cache -j 1 src > report.json)
```

Capture requires a new destination. The receipt hashes the inputs to
this comparison, the executable, each request, stdout, stderr and exit
record, and the generated module. Verification regenerates both module
and receipt using the current comparison sources. In particular,
`receipt.json`'s `sources` records selected files in the **verification
checkout**. It cannot establish which sources built the image. A later
change to `physics/src/lib.rt` fails both the source comparison and
verification against the historical pin. Capturing under a new revision
and accepting its newly printed digest would lose this protection. Keep
the trusted digest independently and require new build evidence for new
physics sources. This check cannot attest execution on an untrusted
machine. Check the AnTT
report separately, including the generated module's declaration count.

## Observations and controls

On Linux, the retained image
`f8af70fe416f1ed3dfcc8c0b2f66c138a546c3a8942fb2b5e9cbbb9e7809e24a`
gave 73 evaluations, comprising 9 initial calls and 64 trial calls.
The model reached 80 slots in ten lines, including 16 skipped slots.
Seven lines admitted a step and three exhausted their budget.
The generated module SHA-256 was
`d5a356a4c322211c5f72346b4bb8780fd5fc8b2829fce5af64eadd0099bcba3e`.
The first generator omitted the list constructor import and the checker
rejected that module. After adding the import, the uncached checker
accepted 13 ledger and 70 generated declarations among 163 project
declarations. All 184 modules including dependencies were elaborated
and kernel checked. The `nat` extension remains trusted. There were no
assumptions, holes or unadmitted dependencies.

For each triple in the [test file](../tests/test_line_ledger.py),
replace the unique original fragment in an isolated copy and rerun
the same check. Use `MUTATIONS` on `LineLedger.antt` with the generated
module omitted, and `INSTANCE_MUTATIONS` on `LineReceipts.antt` with
the unchanged generic proof. All five generic edits and six instance
edits produced exit 1, verdict `rejected:user` and a direct
`TypeMismatch` on the named declaration without unadmitted dependencies.
The instance edits admit an energy tie, omit a missing reply, reset the
second incumbent, lose negative zero, change the accepted gradient's
sign or invent a call for a zero displacement. The isolated checks
leave full-project integration and native release acceptance open.
