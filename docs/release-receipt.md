# Retain the exit of the native release driver

The outer launcher for the historical `403b2a6` attempt recorded 141.
Its successful and failed paths both passed the last lines of the log
through a pipe. With the reader closed, both paths can report 141. The
last TYK2 progress line also precedes its final regression check. Leave
that attempt and its eligibility unchanged. A later replay has its own
identity and exit. This launcher only records new commands it starts.

## Run once

Use a fresh, private Linux job directory with an absolute `JOB` path.
Supply the normal pinned release
environment, upstream, toolchain, resource assignment, private home,
scratch space and caches. Place the reviewed export at `$JOB/project`
with its `.revision` and the expected sibling toolchain. Obtain `REV`
and `UNIDOCK_SOURCE_SHA256` independently from the reviewed checkout
using [the source identity procedure](native-identity.md). Record them,
the outer command, host and environment before launch. Keep the gate log,
absolute paths and detailed build receipts in controlled storage.

```bash
set -eu
umask 077
cd "$JOB/project"
export UNIDOCK_SOURCE_SHA256
python3 -B -m scripts.native_identity . --expect-revision "$REV"
nohup python3 -B -m scripts.release_receipt run "$REV" \
  </dev/null >"$JOB/launcher.log" 2>&1 &
pid=$!
echo "$pid"
```

The launch shell returning zero only indicates a background launch.
Apply affinity and priority to the launcher as usual. Leave `exit` and
`gate.log` exclusively to the helper. Remove outer exit traps and log
pipelines. The fixed direct child is `scripts/ci.sh rattle`. Both of its
output streams go to the same exclusive regular file. No client needs
to be connected for the command to finish.

Wait for the process to finish. Preserve any incomplete outputs, including
launcher errors. The helper syncs the log, publishes `receipt.json` and
then publishes the three-field `exit` marker. Each publication uses a
synced temporary file, a same-directory exclusive hard link and a directory
sync. An existing build tree, gate log, marker or receipt prevents reuse.
Missing either final file disqualifies the attempt, including after a kill
or storage error. Never reconstruct a missing marker.

## Verify separately

At close, store the SHA-256 of the exact receipt along with the independently
expected revision and source pin in the reviewed job index. For review,
retrieve that trusted digest separately and compare the source fields with
the planned pins. Use trusted checker code and a quiescent read-only copy.

```bash
python3 -B -m scripts.release_receipt verify "$JOB" "$TRUSTED_RECEIPT_SHA256"
# Optional second command for viewing the verified log
python3 -B -m scripts.release_receipt verify "$JOB" "$TRUSTED_RECEIPT_SHA256" --log
```

The receipt records UTC start and end around the direct child, its command,
signed return code, terminating signal if observed, errors, source identity
and SHA-256 file inventory. For instance, an explicit 141 and a direct
SIGPIPE yield the same shell status but distinct return codes 141 and −13.
A shell can itself translate a descendant's signal into an ordinary exit.
Only the direct child is observed here.

| Outcome | Meaning |
| --- | --- |
| Run 0 | Direct child exited zero and the release evidence checks succeeded |
| Run nonzero | Child exit or 128 plus signal number. Launch failure or evidence failure after child success yields 125. Inspect the original fields to distinguish collisions |
| Verify 0 | Matching receipt and successful gate |
| Verify 1 | Matching receipt of an unsuccessful attempt |
| Verify 2 | Invalid arguments or unverifiable evidence |
| Verify with log 74 | Log delivery failed. Read the gate result separately without `--log` |

Successful publication requires one fresh native directory and one CI
report directory. The verifier checks the recorded log, exit, immediate
native files and final reports. It cross-checks the job source, action
log, artifact and mutation digests and the staged engine against the
verdict. Each recorded diagnostic requires a matching integer exit code
of 1. An unreadable artifact can leave only the log and exit digests
on a failed receipt. Keep the entire job for investigation.

## What a successful receipt covers

- Every package file is hashed. The manifest must describe the Python
  modules and other files from the reviewed export plus the native
  verdict, with executable `bin/ud2` and `libexec/dock` entries. Both
  the launcher and the verifier derive paths from the export. They reject
  links and unlisted files except interpreter caches for packaged sources.
  The isolated workflow can generate these after staging. The receipt
  binds their bytes without certifying their origin. Verify an untouched
  copy with the same CPython version. Run subsequent work on a separate
  copy to avoid changing sealed caches.
- The single pytest JUnit suite must have consistent case and skip counts,
  at least one executed test and no reported errors or failures. Review
  the collected tests, skips and process environment separately.
- The dispatcher and force-field summaries must name this manifest.
  The dispatcher must report both routes, four cases and template agreement.
  The force-field results must match the source reference. Its launcher
  digest and the TYK2 launcher digest must match the packaged CLI.
  TYK2 must report binary64, the reference inputs, seed, thread count and
  case set, with successful exits, nonempty pose reports and output digests.
  Both reference files are included in the inventory.

Require this independent check before using the compatibility marker.
Older consumers only read the three fields. They cannot establish which
process wrote them. Keep the independent original commands in
[`scripts/ci.sh rattle`](../scripts/ci.sh), including the final TYK2
regression after its summary is written. Receipt verification checks
consistency only. It does not execute the dispatcher, recompute scores
from SDF, check the upstream dispatcher source independently or replay
the action graph, required mutation set and diagnostic semantics.
The receipt does not authenticate events before sealing, certify the host,
measure CPU share or establish scientific acceptance.

The launcher's regression suite, `tests/test_release_receipt.py`, is a
private record, not included in this release. It used real subprocesses,
signals and disconnected pipes with a synthetic release script and
miniature artifacts. In this tree, check the launcher only by a real run
as above. A full native release still requires a new run in the pinned
environment.
