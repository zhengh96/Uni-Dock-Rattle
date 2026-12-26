# Run an existing Linux CPU package

## Use an existing package

The [0.1.0 preview instructions](cpu-preview-results.md#reproducing-the-preview)
give the current asset and manifest identities. When continuing with the
portable example after these checks, return to the checkout with
`cd "$project"` before copying relative paths.

Use a trusted, intact package directory on Linux x86-64 with AVX2.
Keep `bin/ud2`, `libexec/dock`, Python files, `requirements.txt` and
`manifest.json` together. The package runs without Bazel, Rust, the
Rattle compiler, an upstream executable or a GPU. Use a working copy
separate from any sealed build or audit records.

Obtain the package and its manifest SHA-256 from a trusted builder.
Check the digest against a separately saved build record. Computing
a digest from the same download gives no assurance about its origin.
The [historical digest below](#identity-and-limits) applies only to that
package. If you have no package, [build from source](../README.md#build-the-native-cpu-package).

Start in the trusted **project checkout**, using Bash, GNU coreutils and
CPython 3.12 with venv and pip. Set `package` to the absolute path of
the staged package and `manifest_sha` to its 64 lowercase hex digits.
The checkout supplies the checking scripts. The numerical executable
comes from the package. Use an empty environment outside the checkout.
Place `HOME` and `TMPDIR` on a filesystem with enough free space for the
virtual environment and temporary files; a runtime check needs on the
order of hundreds of MiB (see
[resource needs](../README.md#resource-needs)).

```bash
set -euo pipefail
umask 077
project=$PWD
[[ "$package" = /* && "$manifest_sha" =~ ^[0-9a-f]{64}$ ]]
(cd "$package" && printf '%s  manifest.json\n' "$manifest_sha" | sha256sum --check -)
cmp requirements.txt "$package/requirements.txt"
runtime=$(mktemp -d)
python3.12 -I -m venv "$runtime/env"
source "$runtime/env/bin/activate"
python -I -m pip install --require-hashes --only-binary=:all: -r "$project/requirements.lock"
python -I -m pip check
```

The online install above uses the pinned PyYAML 6.0.5 and RDKit 2026.9.3
from [requirements.txt](../requirements.txt) and their dependencies (the
recorded wheels also resolved NumPy 2.5.5 and Pillow 13.0.0). For an
offline installation use the [four verified wheels](#repeat-the-installation)
instead of the pip install line. Keep the environment active. The next
commands check the package against the manifest and run the CLI outside
both source and package directories.

```bash
cd "$runtime"
python -I -B - "$project/examples/tyk2/run.py" "$package" "$manifest_sha" <<'PY'
from pathlib import Path
import runpy, sys
check = runpy.run_path(sys.argv[1])["check_release"]
print("Engine SHA-256", check(Path(sys.argv[2]), sys.argv[3]))
PY
python -I -B -X "pycache_prefix=$runtime/cache" "$package/bin/ud2" --version
python -I -B -X "pycache_prefix=$runtime/cache" "$package/bin/ud2" --dump_config
test -s default.yaml
```

The version string identifies the compatibility interface. The printed
engine digest identifies the native file. The [example checker](../examples/tyk2/run.py)
ignores ordinary Python caches in the package. These commands direct
cache lookup to a fresh location. The check does not reconstruct proof
verdicts or attest to the builder.

Continue with [two short searches](../README.md#run-a-prepared-example)
or [your own prepared inputs](../README.md#distribution-and-upstream-dispatcher).
Keep `project`, `package` and `manifest_sha` in the same shell. The
[offline example guide](community-input.md) also explains how to prepare
the inputs without a package and verify previously completed output
without running the engine. The digest for that last step belongs to
`example/receipt.json`, separate from `manifest.json`.

## UDR-PREVIEW01 • historical package in an isolated Linux environment

The installation protocol UDR-PREVIEW01 (private record, not included in this release)
was frozen in 8165a9f. The 0ffef7d native package completed all three
short EJM42 searches. Each produced three poses in identical SDF bytes.
This verifies an offline installation and repeated use of that package.
The [fresh source build](../README.md#build-the-native-cpu-package)
requires a separate check on the exact proposed export.

## Environment and cost

Linux x86-64, one logical CPU, Ubuntu 24.04 image ID
`6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969`.
The numerical executable and input files came from separate sources.
The container ran as UID 1001, with a read-only root, two writable
temporary filesystems, 2 GiB memory limit, no network, host mounts,
engine checkout or upstream executable. The Python 3.12.2 interpreter
and its required libraries were prepared in advance. Its package
directory was empty. The test used a new virtual environment and pip 24.0.

| Operation measured once | Wall seconds | Apparent size in bytes |
|---|---:|---:|
| Create environment, verify wheels, install, check dependencies and inspect sizes | 10.506 | 183,652,075 for the environment |
| Check inputs, run the example twice, parse output and write the summary | 1.665 | 138,887 for the two runs and summary |
| Read the summary and run the packaged CLI directly in a fresh directory | 0.706 | 67,916 including the manual run directory |

The package occupied 675,677 bytes. Interpreter and supporting libraries
added 70,120,545 and 7,536,984 bytes. These are apparent sizes from
`du -sb`, not peak memory. Intervals exclude downloading, staging,
container startup, compilation and proof checks. They include command
startup. They cannot establish docking speed.

## Repeat the installation

To replay the dependency set, save the following as `wheels.txt`.
These hashes apply to the observed CPython 3.12 Linux x86-64 wheels.

```text
PyYAML==6.0.5 --hash=sha256:16aa9de7f6e3f71936a4bd131b00fe968a35c5964ae7a2af6395c69686860426
rdkit==2026.9.3 --hash=sha256:1c983ae349d85e1947df9dd66a4406177f9a8515bf0f0752f94b39857e910020
numpy==2.5.5 --hash=sha256:704d819265e5d1064d932968e9ee85fff2103ccc78c05b878c06943ba27b8507
pillow==13.0.0 --hash=sha256:42d63be3af4f9b951b199b0a9d23365d37ab14687e6d77b74940432c8515c4ca
```

```bash
# On a connected staging system matching the target
python3.12 -m pip download --only-binary=:all: --require-hashes -r wheels.txt --dest wheels
# On the offline host, with the new environment above active
# Start in the directory containing wheels.txt and wheels/
python -I -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir --find-links=wheels --require-hashes -r wheels.txt
python -I -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir --find-links=wheels -r "$project/requirements.txt"
python -I -m pip check
```

The replay commands have pip enforce the wheel hashes. The recorded run checked them separately with `sha256sum` before installing the package requirements. The
first acquisition timed out downloading RDKit (pip exit 2). The dependent
run stopped before installation (exit 1). Resumable downloads from PyPI
with size and SHA-256 checks succeeded. An earlier rehearsal with copied
site packages is excluded. With the new wheels, pip found no broken
requirements and the isolated run exited zero.

## Identity and limits

| Object | SHA-256 or Git revision |
|---|---|
| Source | `0ffef7dbe293fb47299cdacef5a654dd1c256ce0` |
| Rattle compiler | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Native receipt with 72 rejected controls | `8510c40983344e88e4f615453faa99249f260cb47659f584c6b92769cc31e32f` |
| Compiled dock, verdict and installed dock | `47cbcc985f2107c3bbf598e0c3922b49cd7591fc941d750bed0ad7b2eb657308` |
| Package manifest | `e386faccde8dc3f1fc951a6f11b8f50b403351046db33d9069752897f3e44e15` |
| Separate example driver at 47f3a6b | `a1402f093597570e206e12c859f2aa4f29d63f7679c01e85a7f94b3f822b267d` |
| Each SDF | `224df08cc8c34bef4283f07d3871a20adf21233f615b0639940b4fb829172dff` |
| Controlled archive UDR-20261221-COMMUNITY01 index | `e874a85c25e924a48761f2531a9b615c82bb3603ed01b61102e1769a97caed4b` |

The independent reader verified the input digests, ligand identity and
finite properties. The three pose scores in order were −4.155, −3.751
and −0.661. The receptor has 2,314 conflicting hydrogen labels among
4,667 atoms. This example tests compatibility only. It supplies no
accuracy estimate or new verified CPU share. The archive retains the
failure, successful transcript and raw outputs under access control.
