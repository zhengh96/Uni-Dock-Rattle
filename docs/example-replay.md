# Replay a first search · UDR-EXAMPLEREPLAY01

## What to supply

Use a trusted Linux x86-64 Python 3.12 environment with SQLite serialization
and the [pinned dependencies](../requirements.txt). Supply an authorized
rigid SDF ligand, an explicit-hydrogen PDB pocket and three center
coordinates in Å under the [input restrictions](example-input.md).
Keep the original files, checkout revision and dependency versions.

The controller runs from a trusted checkout. Each search runs from a
fresh working directory and imports the installed runtime from its own
`bin/ud2` in Python isolated mode. Use a clean environment without
editable source installs. The launcher and its dependencies must work
without the checkout. No checkout paths are added to the child interpreter.

First complete the separate native build and package review. Set
`PACKAGE` to the installed runtime directory with 18 files plus its
`manifest.json`. Obtain three SHA-256 digests from that trusted review,
independently of the files to be tested. For an approved EXPORT04
transfer use the `engine` subdirectory and the reviewed transfer entries
for `engine/manifest.json`, `engine/bin/ud2` and `engine/libexec/dock`.
Keep any private scope restrictions in force. The controller checks
every runtime file and its executable status, refuses links or extras
and checks the ELF
program headers. These checks cannot authenticate provenance by themselves
or make it safe to execute an untrusted package.

## Run and read back

Use absolute paths without links. Keep the package and the new attempt
outside the checkout and separate from each other. The parent directory
of `DEST` must already exist. Keep receipts private as they include
command paths, timing and input and output identities.

```bash
set -euo pipefail
umask 077
tool="${PROJECT:?}/scripts/example_replay.py"
args=("${PACKAGE:?}" "${LIGAND:?}" "${RECEPTOR:?}" "${DEST:?}"
      --center "${CX:?}" "${CY:?}" "${CZ:?}"
      --manifest-sha256 "${MANIFEST_SHA256:?}"
      --launcher-sha256 "${LAUNCHER_SHA256:?}"
      --dock-sha256 "${DOCK_SHA256:?}")
pin=$(python3.12 -IB "$tool" run "${args[@]}")
printf '%s\n' "$pin"
python3.12 -IB "$tool" verify "${args[@]}" --receipt-sha256 "$pin"
```

Preserve the printed receipt digest separately. The offline `verify`
command uses the same inputs, environment and package. It regenerates
the case for comparison in temporary storage without launching the
package. Use the separately retained digest for later verification.
The v1 receipt stores the center as three decimal strings. Verification
compares their exact decimal values with the regenerated input's center
using the stored numbers' Python decimal spellings. Equivalent spellings
such as `1` and `1.0` agree. A nonzero string such as `1e-400` cannot
stand in for zero.

* `case/` preserves the relocated manifest, two DMS files, relative
  configuration and expected DOCK3 request. The generated request is
  a preparation check. This tool does not trace bytes sent to the ELF.
* `one/` and `two/` each start with just the two DMS files and
  `input.yaml`. Each retains stdout, stderr, `ud.log` and
  `out/ligand_1.sdf`. The independent reader (`scripts/preview_user.py`) checks
  scores and the ordered ligand graph, also compared with the original
  SDF after kekulization. This cannot validate stereochemistry or
  the physical plausibility of a pose.
* `receipt.json` contains the checked poses and digests. Each launch
  saves its own output digest before the next launch. Costs cover
  elapsed nanoseconds and child CPU seconds per call, plus total elapsed
  and process and child CPU time from package checks through readback.
  Each per-call measurement covers the launched
  `python3.12 -IB .../bin/ud2` command from process creation through wait,
  so it includes Python interpreter startup and input parsing.
  Archive bytes count retained files before writing the receipt.
  Controller startup, installation, build, proof checks, peak memory
  and temporary disk use are outside those totals.
* A failed attempt after directory creation retains partial files and
  `failure.json` with the stage, attempted commands, exit or timeout
  status and elapsed costs. An interrupted host or storage error may
  prevent a final record. Treat any missing or invalid receipt as an
  incomplete attempt. Keep the directory and retry in a new one.

## Decision before testing

This exploratory installation check reuses the disclosed synthetic CCO and
NCC(=O)O pair from [example input](example-input.md) with seed 137 for
embedding and center (0, 0, 0). Pin the reviewed package manifest,
launcher and ELF independently. Move the prepared case and regenerate it
from the authorized original files. Attempt two sequential one-worker
searches with seed 1234567 from separate empty directories. The launcher
must load the runtime package without the source tree. Stop on a failed
check, nonzero exit or a 300 s timeout per launch. Save each attempt,
including failures, separately. Require identical SDF bytes, 1–10 poses,
the original atom and bond identity and complete finite scores. Recheck
the result offline with a separately retained receipt digest.

Use an inert ELF and synthetic output writer in unit tests only. Check
untrusted pins, stale and extra files, bad scores, substituted ligand,
failed launches and altered receipts. Record wall and CPU costs for
diagnosis only. The separate integration run needs an independently
reviewed native package. Neither check estimates docking quality, speed,
proof coverage or release readiness.

## Synthetic checks

Plan `020074cb` preceded the missing-module failure. At `8d75d31a`
the initial checks passed. A second writer could still replace the
first output while leaving the two files identical. Five contradictory
launch records also passed when presented with recomputed receipt
digests. At `d31a9b2c` all six cases were rejected and all 162 tests
passed on Linux, including 27 replay checks. No real engine ran in
these tests. The private UDR-EXAMPLEREPLAY01 file index has SHA-256
`bb837f18b40d71c323955374e79674e9d4abfc65ecb51aeabd8caf8f5c2a5613`.

Review found that the top-level center could contradict the input even
with a matching receipt digest. At `e0b2dd25` ten synthetic changes to
the center passed undetected. After the fix all ten failed verification
and equivalent spellings still verified. All 38 replay tests passed on
Linux. The separate UDR-EXAMPLEREPLAY01-CENTER evidence index has SHA-256
`23ab5e2552e235782de8eb6c752196db781fef332d84b7dd484280940c1e60f6`.

```bash
python3.12 -B -m pytest -q -p no:cacheprovider tests/test_example_replay.py \
  tests/test_example_input.py tests/test_preview_user.py
```
