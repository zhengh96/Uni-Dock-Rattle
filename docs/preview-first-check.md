# Preflight for a first source build

Use this path for a **fresh build**. The build and generated search require
no Uni-Dock reference checkout, executable, ligand or receptor archive.
For an existing package follow the [runtime guide](preview-runtime.md).

## 1. Check the checkout before starting the compiler

Follow the [Linux prerequisites and setup](../README.md#build-the-native-cpu-package)
through the hash-checked `pip install` from `bench/requirements.lock`. Stop before
`scripts/bootstrap.sh`. Use a trusted, complete Git checkout, the
activated Python 3.12 environment and a fresh sibling `../toolchain`
at the revision in `versions.env`. Obtain the engine's full 40-character
`SOURCE_COMMIT` from the independent review of the snapshot you intend
to build. Set `PRIVATE_TMP` to an existing private directory outside
both trees, with an absolute path free of links. Place `HOME`, `TMPDIR`
and `PRIVATE_TMP` on a filesystem with enough free space; the full source
build needs tens of GiB and a runtime check needs on the order of hundreds
of MiB (see [resource needs](../README.md#resource-needs)). For example,
set the three variables to directories on that disk before running the
blocks. Run all blocks from the project root in the same Bash session.

```bash
set -euo pipefail
umask 077
project=$(pwd -P)
log=$(mktemp -d "${PRIVATE_TMP:?}/first.XXXXXXXX")
printf 'Attempt directory %s\n' "$log"
python -IB -m pip check >"$log/dependencies.log" 2>&1
python -IB scripts/preview_first_check.py before --revision "${SOURCE_COMMIT:?}" \
  >"$log/before.json" 2>"$log/before.err"
before=$(sha256sum "$log/before.json" | cut -d' ' -f1)
printf 'Save the before digest independently  %s\n' "$before"
```

Review the JSON before continuing. The [checker](../scripts/preview_first_check.py)
compares both [source identities](native-identity.md), the selected
native input inventory (`scripts/preview_build_input.py`), negative-control
edit sites and host inventory. It imports the release driver's Python
dependencies and records the portable scripts. `programs.bazel` and
`programs.rust` are **requested versions**. The checker verifies the
pins and looks up command names on PATH. It never invokes Bazelisk,
rustup or the compiler. Check the actual executables, GNU utilities,
network access, memory, storage and CPU allocation separately.

If `RATTLE_ROOT`, `USE_BAZEL_VERSION` or `RUSTUP_TOOLCHAIN` conflicts
with the documented path or version, start with a clean environment.
Preserve earlier outputs. This procedure refuses a pre-existing engine
`build/`, generated project `MODULE.bazel.lock` or initial
`../toolchain/rattle/build/`. Use fresh checkouts instead of deleting
old evidence. Review missing commands or errors in the attempt logs.

## 2. Bootstrap once and check the same inputs

The following commands include the actual resource-intensive build.
Follow the [pinned compiler guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source).
This stage can take hours. Keep `before` from step 1.

```bash
scripts/bootstrap.sh >"$log/bootstrap.log" 2>&1
python -IB scripts/preview_first_check.py ready --revision "$SOURCE_COMMIT" \
  --before-sha256 "$before" >"$log/ready.json" 2>"$log/ready.err"
```

The second check recomputes the first report and requires the same
digest. It checks executable status and identical SHA-256 for stage 4,
stage 5 and the installed compiler. Check the actual bootstrap log and
exit status too. Matching files alone cannot attest to a fresh build.
The reports omit wall time and location so their digests bind content,
not a particular attempt or machine.

Save the ready report and digest independently before building.

```bash
READY_JSON="$log/ready.json"
READY_SHA256=$(sha256sum < "$READY_JSON" | cut -d' ' -f1)
printf 'Ready report %s\nReady digest %s\n' "$READY_JSON" "$READY_SHA256"
```

## 3. Build the CPU package

```bash
release_log="$log/release.log"
python -B -m scripts.native_pair --release build/release \
  >"$release_log" 2>"$log/release.err"
```

Only on exit zero, verify the manifest against the stage log.

```bash
package="$project/build/release"
manifest_sha=$(awk '/\/manifest\.json$/ {print $1}' "$release_log")
[[ "$manifest_sha" =~ ^[a-f0-9]{64}$ ]]
(cd "$package" && printf '%s  manifest.json\n' "$manifest_sha" | sha256sum --check -)
printf 'Save the package digest independently  %s\n' "$manifest_sha"
```

Now [record the native directory](first-runtime.md#record-the-native-directory)
in the same shell. Compare the project, toolchain and compiler digests
in `job.json` with `ready.json`. Keep both reports, logs, the complete
capture and the package. Preserve partial attempts on failure.

## 4. Choose a search

* [Portable propane](preview-portable.md#try-it-outside-the-checkout)
  uses `package` and `manifest_sha` from step 3. It checks repeatability
  in a synthetic pocket and binds the package to the saved result.
* [Your SDF/PDB pair](first-runtime.md#check-the-copy-you-intend-to-deliver)
  uses a fresh copy and the saved build identities. Only this route
  supplies the two-search receipt for `scripts/first_runtime.py`.
* [Prepared TYK2 DMS files](../README.md#run-a-prepared-example)
  require authorized inputs. The receipt covers this fixture's searches.
  Its receptor labels limit it to compatibility testing.

Save each receipt digest separately. Return to the project root before
starting another route. No route measures scientific quality or speed.

## UDR-FIRSTCHECK01 · decision before testing

This exploratory check covers one fresh Linux checkout and its sibling
Rattle toolchain. It addresses a path mismatch in the [bootstrap
wrapper](../scripts/bootstrap.sh) and [native driver](../scripts/native_pair.py).
The wrapper honors `RATTLE_ROOT` and can return early on finding an
installed compiler. The release driver always reads `../toolchain`.
A successful bootstrap alone need not prepare that checkout.

Before spending hours compiling, require a common toolchain, expected
engine revision, pinned dependencies, usable release inputs, the
portable first-search scripts and no stale bootstrap or release outputs.
After bootstrap require the same recorded inputs and agreement of the
three compiler files. Fail before starting any build or search. Keep
failed attempts and the pre-bootstrap report digest separately.

Test with small synthetic source exports, placeholder commands that
must never execute and inert stage files. Check real project manifests
and the release driver's dependency imports. Challenge a wrong checkout,
environment overrides, missing programs, stale outputs, source drift,
replaced preflight digest and disagreeing final stages. An internally
consistent fixture cannot prove that a real build succeeds. No private
inputs, reference engine, scientific performance or proof coverage
are involved.

## Controlled checks

Plan `4c2556ea` preceded the missing-module failure. At `fea6ddeb`
21 focused and 29 adjacent tests passed on Linux. The synthetic CLI
used placeholder commands and matching inert stage files. It required
neither an upstream directory nor a connection. A changed Bazel,
Rust or Python package pin and a conflicting toolchain containing
identical compiler bytes were each rejected. No real compiler bootstrap,
release build, installation or docking ran. The private UDR-FIRSTCHECK01
evidence index has SHA-256
`b6c1268211c9598067b72a964c02d61c84767f0525dd165bee1ed62fe4532f9c`.

The input inventory test `tests/test_preview_build_input.py` is a private
record, not included in this release. The other two suites are included.

```bash
python -B -m pytest -q -p no:cacheprovider tests/test_preview_first_check.py \
  tests/test_native_driver.py
```
