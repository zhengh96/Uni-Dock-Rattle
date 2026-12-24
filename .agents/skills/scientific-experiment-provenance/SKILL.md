---
name: scientific-experiment-provenance
description: Seal and independently verify Uni-Dock-Rattle paired redocking run artifacts, including failures. Use for archiving, reproduction and figure-to-run evidence checks.
license: Apache-2.0
---
<!-- Copyright 2026 Hang Zheng. SPDX-License-Identifier: Apache-2.0 -->
# Preserve one immutable run per attempt

Run from the exact checkout or pinned export on the execution host. Use a private external directory for each arm and attempt. Keep credentials out of the archive. Preserve preflight failures separately if a planned input or executable was unavailable.

1. Place the reviewed plan at `plan.json`. Keep original inputs, the frozen dataset manifest and the original runner records under `input/`. Preserve the raw results or an explicit failure record under `output/` and the actual logs under `log/`. Each must be a directory containing files. Keep partial results on failure.
2. Record a JSON execution manifest under `input/` at collection time. Include `plan_sha256`, the exact ordered planned `systems` and integer `seeds` arrays, and the shared fields below. Keep the planned arrays intact even if execution stopped early. When a launcher writes an initial job file without completion metadata, preserve that file unchanged alongside this execution manifest. Never backfill historical records.
3. Record the shared fields in `run.json` from the observed execution. Add `runner_manifest` (the relative path to the execution manifest), `revision` (full Git commit ID) and `dirty` (Boolean). For a dirty checkout preserve tracked differences as `source.patch` and archive all relevant untracked source.

Both JSON records must agree on `arm` (reference or candidate), `binary`, `compiler`, `dataset` (lowercase SHA-256 digests), `hardware`, `environment` (nonempty strings), `started_utc` (ISO 8601 UTC timestamp) and `exit_code` (integer). The dataset digest must match a separate dataset manifest in `input/` and the frozen plan's `dataset` when specified. Confirmation requires that plan field. Use the numerical executable for `binary`. Preserve launcher, package, plan, job and executable identities separately.

Use the actual sanitized command, never evaluate a command from a receipt.

```sh
python3 -m scripts.research seal "$RUN" "$PRE_RUN_PLAN_SHA" --command "$RUN_COMMAND" --exit-code "$RUN_EXIT"
python3 -m scripts.research verify "$RUN" "$RECEIPT_SHA"
```

Store the printed receipt digest separately in the reviewed experiment index with its claim and figure ID. Verify the copy using that independent digest. Refuse overwritten receipts, extra files, missing files, symlinks and altered results. Archive only quiescent directories. Verification rechecks inventory and declaration consistency. A failed run can have a valid receipt.

An independent reviewer must check the pre-run plan record, execution evidence, original dataset manifest and files, build and runtime identities, command, timestamps and actual exit status. Reconcile each expected output and failure against the runner and scientific evaluator. The archive check cannot establish preregistration, historical blindness, actual execution, output completeness or a valid scientific hit.

Rebuild plots from the archived raw inputs in a fresh directory. Record script version and compare output hashes or prespecified tolerances. Two mounts of one volume are one copy. Respect dataset rights when choosing independent storage. For existing non-redocking trials retain their native manifest and validation procedure.
