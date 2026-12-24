# UDR-FIRST-RUNTIME01 · Link a source build to the delivered package

## Check design

The [source preflight](preview-first-check.md) compares inputs across a
bootstrap. The [two-search replay](example-replay.md) checks a runtime
against the three package digests supplied to it. A separately valid pair
of reports can still refer to different Python hosts with identical
launchers and numerical executables.

Test the direct `scripts.native_pair --release` route. Hold the SHA-256
digests of the ready report, job, completed native summary and two-search
receipt independently. Reconstruct the expected staged manifest from the
preflight checkout's host files, license and attribution texts and the
captured dock verdict. Require
the delivered package and both recorded searches to match it. Retain
failure records. Stop without executing a package on missing evidence.

Use synthetic checkout and compiler fixtures, synthetic Bazel actions,
an inert ELF and a Python writer of synthetic SDFs. Challenge a second
host with a valid example receipt, changed verdict and mismatched build
records. Include the matching case. The experiment covers content identity
only. CPU time share is unmeasured and the scientific verification matrix
is unchanged.

## Environment

Use CPython 3.12 with the runtime dependencies pinned in
[requirements.txt](../requirements.txt): PyYAML 6.0.5 and RDKit 2026.9.3
(the observed CPython 3.12 Linux x86-64 wheels also resolved NumPy 2.5.5
and Pillow 13.0.0). Install them in a virtual environment as in the
[runtime setup](preview-runtime.md#use-an-existing-package); the
[runtime guide](preview-runtime.md#repeat-the-installation) lists SHA-256
hashes for offline wheel installation. Place `HOME`, `TMPDIR` and the
report and scratch directory (`$log` below) on a filesystem with enough
free space: allow on the order of tens of GiB for a full source build and
on the order of hundreds of MiB to about 1 GiB for a runtime check; see
[resource needs](../README.md#resource-needs).

## Record the native directory

Complete the [preflight and direct release build](preview-first-check.md)
through step 3. Stay in the same Bash session in the project root.
The first line of the successful driver's stdout names the capture
directory. Require exactly one matching directory and verify that line.
The trailing slash in the glob excludes ordinary files such as the older
`build/native-release.log`. For a preserved attempt set `release_log`
to the original stdout log. Missing preflight records cannot be recovered
by running the checks after the build.

```bash
set -euo pipefail
native_dirs=(build/native-*/)
[[ ${#native_dirs[@]} == 1 && ! -L build ]]
candidate=${native_dirs[0]%/}
[[ -d "$candidate" && ! -L "$candidate" ]]
native=$(realpath "$candidate")
IFS= read -r announced < "${release_log:?}"
[[ "$native" == "$announced" ]]
JOB_SHA256=$(sha256sum < "$native/job.json" | cut -d' ' -f1)
NATIVE_SHA256=$(sha256sum < "$native/native.json" | cut -d' ' -f1)
LAUNCHER_SHA256=$(sha256sum < "$project/bin/ud2" | cut -d' ' -f1)
DOCK_SHA256=$(sha256sum < "$native/dock.verdict" | cut -d' ' -f1)
printf 'job %s\nnative %s\nlauncher %s\ndock %s\n' \
  "$JOB_SHA256" "$NATIVE_SHA256" "$LAUNCHER_SHA256" "$DOCK_SHA256"
```

Preserve these digests independently with both preflight reports, the
package manifest digest, the checkout, logs and complete native directory.
Review the build and package before executing it.

## Get the package digests

After the direct release build in
[preflight step 3](preview-first-check.md#3-build-the-cpu-package),
`package` names the staged package (normally `$project/build/release`).
Compute the three values from its build outputs; no private checklist is
required:

| Name | File in the staged package |
| --- | --- |
| `MANIFEST` | `manifest.json` |
| `LAUNCHER` | `bin/ud2` |
| `DOCK` | `libexec/dock` |

```bash
MANIFEST_SHA256=$(sha256sum < "$package/manifest.json" | cut -d' ' -f1)
LAUNCHER_SHA256=$(sha256sum < "$package/bin/ud2" | cut -d' ' -f1)
DOCK_SHA256=$(sha256sum < "$package/libexec/dock" | cut -d' ' -f1)
printf 'manifest %s\nlauncher %s\ndock %s\n' \
  "$MANIFEST_SHA256" "$LAUNCHER_SHA256" "$DOCK_SHA256"
```

`manifest.json` is written by [scripts/stage.py](../scripts/stage.py)
during `python -B -m scripts.native_pair --release build/release`; the same
run prints `<digest>  <package>/manifest.json` to stdout, and
[preflight step 3](preview-first-check.md#3-build-the-cpu-package) checks
that line. `bin/ud2` is the staged copy of the checkout's `bin/ud2`;
`libexec/dock` is the staged copy of the captured native `dock`, whose
bytes equal the native directory's `dock` and `dock.verdict`. The
manifest's own `sha256` entries for `bin/ud2` and `libexec/dock` must
match the last two commands:

```bash
python3.12 - "$package/manifest.json" <<'PY'
import json
from pathlib import Path
import sys

manifest = json.loads(Path(sys.argv[1]).read_text())
for rel in ("bin/ud2", "libexec/dock"):
    print(rel, manifest["sha256"][rel])
PY
```

Keep these digests outside the package. They are the `MANIFEST`,
`LAUNCHER` and `DOCK` values passed to
[firstcold_real.py](../scripts/firstcold_real.py) and the
`--manifest-sha256`, `--launcher-sha256` and `--dock-sha256` pins in
[example_replay.py](../scripts/example_replay.py). If you
received a package rather than built it, obtain the values from the
builder's independent record; recomputing them from the same download
alone does not attest origin.

## Check the copy you intend to deliver

For this route set `LIGAND` and `RECEPTOR` to the absolute paths of your
authorized [supported SDF and PDB files](example-input.md), and `CX`,
`CY`, `CZ` to the pocket center in Å. Use the same trusted checkout
and Python 3.12 environment. The following creates a new working copy
outside the checkout and leaves the built package untouched.

```bash
work=$(mktemp -d "${log:?}/runtime.XXXXXXXX")
PROJECT=$project
PACKAGE="$work/engine"
DEST="$work/search"
MANIFEST_SHA256=$manifest_sha
cp -a -- "$package" "$PACKAGE"
printf 'Package %s\nAttempt %s\n' "$PACKAGE" "$DEST"
```

Continue with [Run and read back](example-replay.md#run-and-read-back)
in the same shell. That block runs two searches, prints the receipt
digest `pin` and verifies the saved example. Retain `pin` independently
as `RECEIPT_SHA256`. A portable propane receipt or a prepared TYK2
receipt cannot replace this `example-replay-v1` record.

For the final offline check, recover the four digests below from your
separate record. Point `PACKAGE` to the copy now under review, `DEST` to
the saved two-search directory, `READY_JSON` to the ready report and
`native` to its original capture. Use quiescent copies with no symbolic
links. Keep the package and attempt outside the checkout and use the
same input paths and center.

```bash
python3.12 -IB scripts/first_runtime.py "${READY_JSON:?}" "${native:?}" \
  "${PACKAGE:?}" "${LIGAND:?}" "${RECEPTOR:?}" "${DEST:?}" \
  --center "${CX:?}" "${CY:?}" "${CZ:?}" \
  --ready-sha256 "${READY_SHA256:?}" --job-sha256 "${JOB_SHA256:?}" \
  --native-sha256 "${NATIVE_SHA256:?}" --receipt-sha256 "${RECEIPT_SHA256:?}"
```

Require exit zero. The [reader](../scripts/first_runtime.py) reconstructs
the pre-bootstrap digest embedded in the ready report, checks the current
source inventory and release inputs, and compares the job's project,
toolchain and compiler identities with preflight. It checks the control
names and exit codes, action log digest, compiler and dock verdict action,
retained `dock` and `dock.verdict` bytes. It uses the expected 21 host
files, the three license and attribution texts and that ELF digest to
derive the exact staged manifest. The existing
offline reader checks the delivered tree and saved searches against
those expected identities. Git checkout identity uses local Git commands.
No package program, build or search is launched by this check.

The returned `first-runtime-v1` summary retains `qualified=false`.
Identical bytes can come from multiple builds. The checker cannot attest
to execution, prove the origin of an externally supplied digest or validate
every proof edge, probe or mutation diagnostic. Retain the original
execution logs and review the full gate separately. A two-target historical
preview or the TYK2 gate (private record, not included in this release) cannot substitute for the
direct release and example records here.

## Controlled results

Plan `0931d684` preceded the tests. A modified `ud2/config.py` with a
regenerated package manifest passed the example's own verification under
its new pins. The combined check rejected this cross-pair. At `93cac77c`
matching null compiler values in both records let the action reader infer
the compiler from its first action. At `b050a274` this control failed as
required. The matching synthetic export passed the CLI. The following
216 Linux checks passed, including 20 for this reader.

```bash
python3.12 -B -m pytest -q -p no:cacheprovider tests/test_first_runtime.py \
  tests/test_preview_first_check.py tests/test_example_replay.py tests/test_native_actions.py
```

The private evidence index SHA-256 is
`f144a94d93bef61a22591c75633322f2ef2911bbc29289ff18834fda3a4c3129`.
These tests used a synthetic writer. An actual fresh build and real
two-search receipt for the same revision still need independent review.
