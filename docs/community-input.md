# Offline TYK2 input and result check

This is a development example using the previously exposed EJM42 fixture.
It requires permission to use two DMS files supplied by the user. Keep
them and all outputs private. The tool performs no downloads. Neither
the upstream executable nor a reference build is needed.

## One command from an existing package

Use a trusted native package, its independently saved manifest SHA-256,
and Python 3.12 with the [runtime dependencies](preview-runtime.md).
The [helper](../bench/community_input.py) and [original example](../examples/tyk2/run.py)
must be in their repository layout. Start in the project root, then run
from an empty private directory. Set `package`, `source` and `manifest_sha`
beforehand. Use absolute paths for the two locations.

```bash
set -euo pipefail
umask 077
helper=$(realpath bench/community_input.py)
work=$(mktemp -d)
cd "$work"
python -I -B "$helper" run "$package" "$source" example --manifest-sha256 "$manifest_sha"
```

The last line is the SHA-256 of `example/receipt.json`. Record it separately.
Keep the protected directory intact, including the two console logs. A failed
run may leave partial files. Inspect those before choosing a new destination.
The helper refuses to reuse any existing destination.

### Local source options

* A directory containing `ligand_ejm42_enriched.dms` and `receptor_enriched.dms`.
* The root of a local unidock-agent snapshot containing
  `unidock/unidock_engine/test/data/ff_minimize/tyk2`.
* A local tar, compressed tar or ZIP containing the same repository path.
  A single enclosing directory named
  `unidock-agent-bd2c5a876ac95e2047f53b2faf5c34325614fa6e` is also supported.

Only those two named files are copied, each after checking its bytes against
the existing independent pins for upstream `bd2c5a8`. This identifies the
fixture only. No archive path becomes a destination path. Use a trusted
local snapshot, since parsing a damaged or oversized archive can consume
resources. The tool does not authenticate unrelated repository contents.

If only the independent inputs are needed, run the following in place of
the full example. This needs no engine package and performs no search.

```bash
python -I -B "$helper" prepare "$source" prepared
```

`prepared/input.yaml` refers to `data/` relative to the process working
directory. To use the configuration, run the packaged CLI from inside
`prepared/`. The complete example also includes a portable `input.yaml`.
Keep manual experiments in a separate copy so they cannot add output
files to the archived example.

## Check a completed example without the engine

Use the same trusted scripts and Python dependencies, plus the saved
receipt digest in `receipt_sha`. The example directory may have moved.
The original inputs, upstream tree and package are no longer required.

```bash
python -I -B "$helper" verify example "$receipt_sha"
```

Verification runs no subprocess. It checks the complete regular file
inventory, both YAML requests, the portable configuration, logs, original
summary and both SDFs. It reads the local copies of the two pinned DMS files
and repeats the example's SQLite and RDKit checks on each SDF, including
the ordered graph, score identities, pose indices and displacement. The
absolute data directory saved in the receipt is used only for comparing
the two original YAML files. Keep the receipt private. The reader shares
the example's scientific checks and cannot independently establish which
program ran before the digest was recorded.

## Scope and check design

For the initial compatibility check use one invocation of the existing
[two-search example](community-tyk2.md) with the [historical package and
independent manifest pin](preview-runtime.md), Python 3.12 and one CPU.
Start from a local source snapshot. Compare both copied inputs against
the established SHA-256 pins. Require the two SDFs to agree with each other
and compare them with the recorded historical output. Keep any mismatch.
Independently read the fixture, configuration, poses and summary after
moving the private example directory. Reject modified results and stale
files without running the engine again. Retain failures in separate paths.

The prepared receptor has conflicting hydrogen labels for 2,314 of 4,667
particles. This checks compatibility and local repeatability only. It
does not test docking quality, speed or verified CPU time share.

## Observed compatibility

At helper revision `038befe`, the separate `prepare` command used the two
local files. The `run` command used the unpacked upstream snapshot. The
copied inputs and portable configurations matched across both routes.
The historical `0ffef7d` package with the [previously recorded manifest
and verdict](preview-runtime.md) returned three poses per search. Both
SDFs matched the historical SHA-256
`224df08cc8c34bef4283f07d3871a20adf21233f615b0639940b4fb829172dff`.
The portable YAML SHA-256 was
`6d9d2c6bb20cebf3bb224e938e2e4a8b5fc7dce9e314ccd757ebd95074cdcd67`.

This was one Linux CPU using existing Python 3.12.2 and RDKit 2026.09.3
dependencies. After moving the example, the read-only verifier reproduced
the summary byte for byte with an empty executable search path. The first
extra-file check failed to start its interpreter (127). Using the absolute
interpreter path, the verifier rejected a copy with an extra SDF (2).
The original two searches were retained. Tar and ZIP handling was tested
on synthetic archives. No new source build or clean installation was tested.

Run the included tests from the project root. The separate test of the
historical two-search example, `tests/test_community_tyk2.py`, is a
private record, not included in this release.

```bash
python -B -m pytest -q tests/test_community_input.py
```
