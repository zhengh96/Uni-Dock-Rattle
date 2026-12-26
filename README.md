# Uni-Dock-Rattle

Uni-Dock-Rattle runs CPU docking on prepared ligand and receptor DMS
databases and writes SDF poses and scores. Its Linux x86-64 package
combines a [Rattle](https://github.com/anthropics/rattle) numerical
executable with a Python `ud2` launcher and Python API.

**Research preview.** We used docking to study what Rattle can verify
in scientific software. On a previously seen 396-system panel, the frozen
CPU preview used 37.42% less command CPU time than the pinned reference.
Eight of nine quality endpoints could not rule out regression.
Reviewed instructions with function-level numerical and mutation checks
accounted for an estimated 14.81% of whole-command CPU time. Runtime
preconditions remain open. New builds are unmeasured.

Read the [study results and limitations](docs/cpu-preview-results.md)
and [execution counting rules](docs/verified-share.md). Active development
is paused. We welcome independent replication of the frozen preview.

| Goal | Start here | What you need |
|---|---|---|
| Reproduce the released CPU examples | [Installation, two propane searches and two TYK2 searches](docs/cpu-preview-results.md#reproducing-the-preview) | Linux x86-64 AVX2, Python 3.12, curl and a fresh working directory |
| Run without building Rattle or installing Python | [CPU container and two example searches](docs/container-runtime.md) | The public CPU image archive or a local Docker build, Docker on Linux x86-64 with AVX2 |
| Rebuild the engine with a prebuilt Rattle compiler | [Install the pinned compiler and standalone AnTT](containers/toolchain/README.md#receiver) | A reviewed tool image, authenticated sources and the native build dependencies below |
| Run an existing package | [Install the runtime and check the CLI](docs/preview-runtime.md#use-an-existing-package) | A trusted package, an independently saved manifest digest, Linux x86-64 with AVX2 and Python 3.12 |
| Try a first search without external data | [Generate a synthetic pocket and check two searches](docs/preview-portable.md) | The runtime above and three scripts for search and independent readback. This checks execution and repeatability only. |
| Dock a prepared example | [Two offline TYK2 searches and result verification](docs/community-input.md) | The runtime above, this checkout's example scripts and two authorized EJM42 files |
| Try your own rigid ligand | [Prepare, move and verify an SDF/PDB case](docs/example-input.md) | A neutral rigid C/H/O ligand and a connected neutral C/H/N/O receptor with explicit hydrogens and complete PDB connectivity. Check the structural restrictions before preparing the files. |
| Build your own package | [Native build](#build-the-native-cpu-package) and [first search](docs/preview-first-check.md#4-choose-a-search) | A clean checkout, the pinned Rattle toolchain and build dependencies |
| Review an implementation | [Full engineering audit](#full-engineering-audit) | The build environment and a separate pinned upstream checkout for fixtures and dispatcher tests |

The source code in this repository is licensed under [Apache-2.0](LICENSE).
This development preview provides source and reproducible build materials.
The prebuilt CPU package is distributed with the release checksums. The
runtime Docker recipe and a Docker save archive of the candidate C image are
included. The CPU image is also published at
`docker.io/zhengh96/unidock-rattle:0.1.0-cpu-preview`. The frozen source snapshot,
CPU package and image archive are
available from the [0.1.0 CPU preview release](https://github.com/zhengh96/Uni-Dock-Rattle/releases/tag/v0.1.0-cpu-preview).
The replay tools were added to `main` after the release and are absent from the frozen tag.
If you have only this source tree, start with the native build. The
reference executable and its objects are used solely for separate
comparisons. The candidate does not import, link or call them.

## Run a prepared example

With the [runtime active and package checked](docs/preview-runtime.md#use-an-existing-package),
set `source` to the absolute path of a local fixture directory, upstream
snapshot or supported archive. See [accepted layouts](docs/community-input.md#local-source-options)
or [obtain just the two files](docs/community-tyk2.md#prepare-the-package-and-the-data)
if you have permission. Use a new private directory outside the checkout.

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
cd "$work"
python -I -B "$project/bench/community_input.py" run "$package" "$source" example \
  --manifest-sha256 "$manifest_sha" | tee run.log
receipt_sha=$(tail -n 1 run.log)
python -I -B "$project/bench/community_input.py" verify example "$receipt_sha"
pwd
```

Save the printed receipt digest independently. It covers the completed
example. The package manifest digest identifies the software. Keep both
inputs, configurations, logs and structures private. A successful check
finds one to three poses and two byte-identical SDFs under
`example/search/run-{1,2}/out/`. Read `example/search/summary.json`
for scores and displacement from the input. The fixture has known
[labelling errors](#reference-evidence). It tests local repeatability
and file handling, with no inference about docking accuracy or speed.

Use one writer per output directory. Wait for a successful exit before
reading results. Replacing existing files requires hard-link support.
See [rerunning a batch](docs/publication.md) for recovery after I/O errors.

For your own inputs use the [CLI and Python entry points](#distribution-and-upstream-dispatcher).
For a check without molecular data, the [synthetic gradient example](docs/preview-gradient.md)
uses a separate numerical probe from the native build directory.
For offline readback of two saved search outputs, use the
[standalone output reader](docs/preview-user.md). For saved numerical
requests and replies, use the [recorded-search reader](docs/preview-real-reader.md).
The controlled 1G9V repeatability procedure is in the
[1G9V guide](docs/firstcold-real.md).

## Resource needs

These are historical measurements on Linux x86-64. The rows used different
resource limits and builds. Plan separately for compiler bootstrap, package
verification and the optional full proof audit.

| Step | Measured | Cores | Memory | Disk |
|---|---|---|---|---|
| Rattle bootstrap, `scripts/bootstrap.sh` | 169 min 50 s wall, 874 min user, 125 min system | 24 logical CPUs, `JOBS=24` | not measured. The [pinned Rattle guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) gives 32 GiB and four to six hours on 12 cores | 8.3 GiB for `../toolchain` after bootstrap |
| Initial native compilation only, 144 build actions | about 31 min (1862 s) | 2 | not measured | not measured |
| Complete `scripts.native_pair --release` with an existing compiler, staged dependencies, numerical probes and 174 negative controls | 4 h 45 min (17121 s) | 16 logical CPUs | not measured | not measured |
| Full fresh proofs, `scripts/ci.sh proofs`, earlier serial audit | 6 h 38 min | 2 | not measured | not measured |

The Docker source build runs both bootstrap and the complete native release.
The first compilation is part of that release. Most of the remaining work
checks that deliberately changed kernels fail verification. A completed
package or runtime image needs none of these steps to run a search.
For a separate proof audit, `PROOF_AUDIT_JOBS` controls concurrent checks.
The default uses half the available CPUs, rounded down with a minimum of one.

Total disk for a complete source build was not measured. Plan for the
toolchain, Bazel's output base and the engine `build/` directory together:
allow on the order of tens of GiB of free disk for a full source build
(the measured toolchain alone was 8.3 GiB after bootstrap). For installing
and running the runtime, allow on the order of hundreds of MiB to about
1 GiB for a virtual environment, temporary files and short example runs
(the recorded environment was about 184 MB apparent size). Allow another
2 MB for the CPU package with notices, plus space for inputs and outputs.

Place `HOME`, `TMPDIR` and any controller scratch directory such as
`PRIVATE_TMP` on a filesystem with enough free space. Build caches for
pip, rustup and Bazel live under `HOME`, and temporary files use `TMPDIR`;
a small system partition can fill during a build or a run.

## Python dependencies

Both the build and runtime use CPython 3.12. Version constraints are kept
in two requirement files. Two lock files pin the exact Linux x86-64 wheels
by SHA-256: [requirements.lock](requirements.lock) for the runtime and
[bench/requirements.lock](bench/requirements.lock) for the build, which
also records Pygments 2.21.0 and the other test dependencies. Installing
from them with `--require-hashes` rejects any other file, from PyPI or a
mirror. The runtime set is [requirements.txt](requirements.txt):
`pyyaml==6.0.5` and `rdkit==2026.9.3` (observed as RDKit 2026.09.3 at
runtime). The recorded CPython 3.12 Linux x86-64 wheels also resolved
NumPy 2.5.5 and Pillow 13.0.0. The build and test set is
[bench/requirements.txt](bench/requirements.txt): `cmake==3.31.10`,
`ninja==1.13.2`, `numpy==2.5.5`, `packaging==26.4`, `pybind11==2.13.6`
and `pytest==9.2.0`, plus the runtime requirements through
`-r ../requirements.txt`. For a runtime-only environment:

```bash
python3.12 -m venv .venv-runtime
source .venv-runtime/bin/activate
python -I -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python -I -m pip check
```

For a build and test environment use `python -m pip install --require-hashes
--only-binary=:all: -r bench/requirements.lock` from
[build the native CPU package](#build-the-native-cpu-package).
The [runtime guide](docs/preview-runtime.md#repeat-the-installation) lists
SHA-256 hashes for the four observed runtime wheels for offline
installation from a matching wheel directory.

## Build with Docker

Use a Linux x86-64 host with AVX2, Docker with BuildKit and network access.
The image build runs the full Rattle bootstrap and the release build, so it
needs the time, memory and disk in the table above, all inside Docker's data
directory. The build checks the source tree before and after the bootstrap
with [the identity checker](docs/native-identity.md). A Git clone is checked
against the commit in `.git`.

```bash
git clone https://github.com/zhengh96/Uni-Dock-Rattle.git
cd Uni-Dock-Rattle
docker build --platform linux/amd64 --build-arg JOBS=8 -t uni-dock-rattle .
docker run --rm uni-dock-rattle --version
```

The build keeps the compiler bootstrap in a separate Docker layer.
Keep the builder cache to reuse it when only the engine changes or when
retrying the package build. The full engine source is still checked on
both sides of that layer. The build downloads Bazel 9.3.1 directly.
For a local mirror, set `--build-arg BAZEL_URL=URL` to the Linux x86-64
binary. Its SHA-256 is checked before execution regardless of the mirror.
The default Bazel URL requires HTTPS. An explicit `BAZEL_URL` may also
use HTTP. Keep credentials out of build arguments. Intermediate layers
can contain the checkout's Git history, so keep the build cache private.

A source archive made with `git archive`, including a GitHub source
download, contains no `.git`. Its `.revision` file names the exact commit.
The build also needs the SHA-256 pin of the exported files, obtained
separately from a trusted Git checkout of the same commit. The build stops
if any file differs from that commit.

```bash
# In a trusted checkout of the commit named in the archive's .revision
pin=$(python3 -I -B scripts/native_identity.py --git-pin --archive \
  --expect-revision "$(git rev-parse HEAD)" .) || exit 1
# Set PROJECT_EXPORT to the unpacked directory and keep this shell open.
cd "${PROJECT_EXPORT:?set the unpacked archive directory}" || exit 1
docker build --platform linux/amd64 --build-arg JOBS=8 \
  --build-arg UNIDOCK_SOURCE_SHA256="$pin" -t uni-dock-rattle .
```

The build downloads the pinned Rattle source as a GitHub archive and
retries on network failures. For an offline or unreliable network, save
that archive as `rattle.tar.gz` in a new directory and add
`--build-context rattle-source="$dir"`. That option needs BuildKit. With
the legacy builder, serve the saved archive from a mirror instead and add
`--build-arg RATTLE_URL=<address>`. `PIP_INDEX_URL` and
`RUSTUP_DIST_SERVER` likewise select mirrors for the Python wheels and the
Rust toolchain. The default Rattle download requires HTTPS. For this archive the build allows
plain HTTP only for an explicit `RATTLE_URL`. Integrity comes from the pins,
not from the transport. In every case the build requires the archive's
embedded commit to equal `RATTLE_REV` and the unpacked files to match the
full Git tree pin in [native identity](docs/native-identity.md), so a mirror
must serve the same archive.

```bash
source versions.env
dir=$(mktemp -d)
curl -fL --retry 5 --retry-all-errors -o "$dir/rattle.tar.gz" \
  "https://codeload.github.com/anthropics/rattle/tar.gz/$RATTLE_REV"
```

`JOBS` sets the bootstrap parallelism and defaults to 2. The runtime image
contains the package under `/opt/udr` with PyYAML and RDKit, runs as an
unprivileged user and starts `ud2`. The end-to-end image build has been run for
candidate C. The resulting image config ID and archive checksum are recorded
in the release evidence. The [runtime recipe](containers/runtime/Dockerfile)
packages the pinned distribution context and is described in the
[container guide](docs/container-runtime.md).

## Build the native CPU package

Start in a clean Git checkout on Linux x86-64 with AVX2. Use Bash 4.4+,
GNU coreutils 8.31+, Git, GCC, binutils with `ld.bfd`, `taskset`, Python 3.12
with venv and pip, rustup and [Bazelisk](https://bazel.build/install/bazelisk)
installed as `bazel`. The pins select [Bazel 9.3.1](.bazelversion) and
[Rust nightly 2026-08-15](MODULE.bazel). The test suite was run with GCC 13.3.0 and
GNU binutils 2.40 (conda-forge `gcc_linux-64` and `binutils`). Allow network access for dependencies
and the time, memory and disk in [resource needs](#resource-needs). The release includes a Linux CPU package and a runtime Docker recipe, so
ordinary use does not require a Rattle compiler bootstrap. Source builds still
require the pinned toolchain and dependencies. Allow
additional time and disk space for Bazel, diagnostics and the negative
controls. The build checks both [source inventories](docs/native-identity.md).
Place `HOME` and `TMPDIR` on a filesystem with enough free space for build
caches and temporary files. Keep logs and outputs under `build/` or outside
the checkouts. Use a new sibling `../toolchain` as required by the local
override in `MODULE.bazel`.

```bash
set -euo pipefail
source versions.env
git clone https://github.com/anthropics/rattle.git ../toolchain
git -C ../toolchain checkout --detach "$RATTLE_REV"
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r bench/requirements.lock
```

The dependencies installed here are pinned in
[bench/requirements.lock](bench/requirements.lock) and described in
[Python dependencies](#python-dependencies).

To reuse a reviewed compiler, follow the [tool image receiver instructions](containers/toolchain/README.md#receiver)
now, before creating any files in `../toolchain/rattle/build`. Continue
with the [native gate](#full-engineering-audit) for a fresh engine build
and fresh verification. Record this as a prebuilt compiler run. The image
supplies neither Bazel nor the engine dependencies.

For a first build **from source**, keep the compiler build directory absent.
For the package alone, continue with [first source build](docs/preview-first-check.md)
**before bootstrap**. That procedure performs the preflight, bootstrap and
direct release build once. It writes the package to `build/release` and
keeps the release log outside the checkout. Record the
[native directory and digests](docs/first-runtime.md#record-the-native-directory)
before trying the [generated search, your SDF/PDB pair or prepared TYK2](docs/preview-first-check.md#4-choose-a-search).
Only the SDF/PDB procedure links the saved searches to this direct build.

For a full audit, go directly to the [three gates](#full-engineering-audit)
to avoid repeating the native build. The native check includes Rattle verdicts, numerical probes and
deliberately broken kernels that must be rejected. Neither the upstream
checkout nor a reference engine build is required for this command.

The bootstrap uses upstream's stage comparison. The compiler itself is trusted.
See [Rattle's assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
AnTT acceptance of standalone mathematical lemmas is distinct from a Rattle verdict on
the executable. Neither alone measures the quality of a docking or ranking protocol.

## Full engineering audit

Start after the setup above. If you already completed bootstrap for this
checkout, omit the bootstrap line. Use a fresh sibling checkout for the unmodified dispatcher and test
fixtures. Respect the terms for each input. The tests need the upstream
files even though the candidate runs its own engine.

```bash
set -euo pipefail
source .venv/bin/activate
source versions.env
scripts/bootstrap.sh
git clone https://github.com/dptech-corp/unidock-agent.git ../upstream
git -C ../upstream checkout --detach "$UNIDOCK_REV"
rustup toolchain install nightly-2026-08-15 --profile minimal
export RUSTUP_TOOLCHAIN=nightly-2026-08-15
scripts/ci.sh development
scripts/ci.sh proofs
scripts/ci.sh rattle
```

Keep each command's exit status and the directory it prints under
`build/ci-*`. The development gate runs a Rust test harness, which
receives no native proof or CPU coverage credit. The proofs gate audits
standalone lemmas, implementation bindings and deliberate mutations.
The Rattle gate builds and checks a new release, runs the dispatcher,
force-field and TYK2 regressions, and leaves the package under
`build/ci-rattle.*/release`. A manifest may appear before the final
regression finishes. Require the complete command to exit successfully.
For unattended runs in a fresh export, use the [release receipt launcher](docs/release-receipt.md)
to preserve the child exit even if the log reader disconnects. Run it in place of
the final gate, in a separate job directory with no previous build outputs.
Review the JUnit failures and skips. Tests requiring private historical
captures cannot be reproduced from the checkout alone.

These engineering checks leave the [scientific acceptance criteria](docs/prospective-validation.md)
open. See [proof scope](docs/proofs.md), the [Cartesian obligations](docs/cartesian-objective.md)
and the [research protocol](docs/research-protocol.md) for conditions,
prior data exposure and remaining work.

## Reference evidence

The C++ reference is an optional comparison for contributors. Use the
pinned upstream checkout above and a C++17 compiler with OpenMP, Python
development headers and the benchmark environment with CMake, Ninja
and pybind11. Keep the reference separate from the candidate package.

```bash
source versions.env
scripts/build-reference.sh
scripts/probe-reference.sh
mkdir -p runs
python bench/tyk2.py build/reference/bin/ud2 \
  ../upstream/unidock/unidock_engine/test/data/ff_minimize/tyk2 runs/reference
```

The following reference results are a private historical record, not
included in this release. On 2026-12-19, GCC 11.4, Release, binary32,
OpenMP, Xeon Platinum 8457C, Linux x86-64, the 0.4.8 reference suite
passed 44,664 assertions across 304 cases. The Python extension
loaded and exposed version 0.4.8. Two single-threaded CLI runs with seed 12345 produced
matching SDF SHA-256 hashes for all eleven TYK2 smoke cases.
The runs used the pinned source exported with git archive. Times include process creation
and shared storage and do not constitute performance measurements.

The fixture is a single prepared ligand. Its receptor has inconsistent Vina hydrogen
labels on 2,314 of 4,667 particles. Use it for compatibility and rejection tests only.
The first mismatch is atom 60, a histidine nitrogen labeled as hydrogen. See
[the regression test](tests/test_dms.py). Input heavy-atom displacement is measured in the
receptor frame without fitting or permutation. It tests output integrity and does not
measure crystal pose recovery. The reference writes Cartesian termination diagnostics
only for Cartesian minimization. Internal minimization has the energy fields alone.
The Vina sum check propagates the SDF rounding intervals through the reference's two
binary32 additions. The reported residual remains visible even for large box penalties.

## Scope of this development release

This development release ships the source, proofs, build scripts and the
tests that run without private records. Most experiment records under
`evidence/` and the readers and tests that load them, including benchmark
conversion, fixed-coordinate, redocking, screening and timing studies, are
kept out of it for now. They cite private revisions and benchmark data
whose redistribution terms are still under review.

Three records stay because [scripts/ci.sh](scripts/ci.sh) and
[scripts/release_receipt.py](scripts/release_receipt.py) compare against
them:

| File | Content | Basis for inclusion |
|---|---|---|
| [evidence/pair-binding.json](evidence/pair-binding.json) | SHA-256 of four proof binding source files and the expected outcome of 11 binding controls | Derived from this repository's own Apache-2.0 sources |
| [evidence/development-tyk2.json](evidence/development-tyk2.json) | Input digests and regression values for the TYK2 fixture | Calculated from the upstream Uni-Dock example |
| [evidence/ff-source-reference.json](evidence/ff-source-reference.json) | Force-field and Vina score values for the same fixture | Calculated from the same example |

The upstream repository has an Apache-2.0 license. Redistribution rights
for the two TYK2 databases remain unresolved. This package omits those
inputs. See the [TYK2 instructions](docs/community-tyk2.md) for their
source and how to run the example with an authorized local copy.

Many documents under `docs/` still describe historical runs, CPU share
measurements and private pilots. Where a document cites a record, plan,
reader or test that is not in this tree, it marks it as a private record,
not included in this release. Those passages are historical summaries.
They cannot be replayed from this tree, and their numbers cannot be
checked against evidence here. The commands in the guides run against
files present in this tree, with the inputs each guide names.

## Distribution and upstream dispatcher

Keep the entire staged package together and the [runtime](docs/preview-runtime.md#use-an-existing-package)
active. In a fresh working directory, run `"$package/bin/ud2" --dump_config`.
Edit `default.yaml` to provide the two DMS paths, pocket center and size
in ångströms, and a fresh output directory. Relative paths start at the
process working directory. Run `"$package/bin/ud2" --log ud.log default.yaml`.
The historical validation of the YAML path and selection rules is a private
record, not included in this release. The rules are implemented in
[ud2/config.py](ud2/config.py) and [ud2/dms.py](ud2/dms.py).

The [configuration reader](ud2/config.py) handles `screen`, `score`,
`optimize`, `randomize` and `mc`. The generated template requests free
search, 512 chains, 40 Monte Carlo steps and no torsion library. Explicitly
set your search budget in free mode. CLI and Python preset schedules
can differ. `benchmark_one` is a placeholder and nonzero `rng_period`
is unsupported. This package has no GPU backend or raw structure preparation.

For a CLI `screen` run, set `search_mode: thorough` under `Settings` to
request 69 chains with 20 Monte Carlo steps per chain. This optional
preset adds five chains to `fast` (64 × 20) and requests fewer steps
than the default `balance` (128 × 30). It overrides `Advanced.exhaustiveness`
and `Advanced.mc_steps` after validation. Other settings and task rules still
apply. The Python API does not accept `thorough`. For the same schedule,
use `search_mode="free"`, `exhaustiveness=69` and `mc_steps=20`.

For Python, put the trusted package root first on the import path outside
the checkout. Use `from pipeline import run_docking_pipeline` or
`from unidock_engine.api.python import pipeline`. Both expose the same
[function and argument order](unidock_engine/api/python/pipeline.py).

The pinned reference's own template points to JSON. Passing it straight
back to that CLI exited with code 1 because both DMS keys were missing.
The replacement exports the two keys. In the development and Rattle CI
gates, [workflow.py](bench/workflow.py) sets the TYK2 paths, box, score
mode, decomposition, output and thread count on a fresh template. It checks
the selected log and compares every SDF byte to both dispatcher routes.

For the separate reference control, copy the resulting
`dispatcher/template/default.yaml` to a clean directory on the same host
and run the reference there using its absolute path with
`--log score.log default.yaml`. In a private historical record, not
included in this release, the Linux reference and development build
881c2f7 each wrote one 35-atom record with pose score −2.758 and affinity
−2.764 kcal/mol. The SDF bytes between engines differ. This checks one
fixed pose, with the fixture limitations above. The included
[evidence/ff-source-reference.json](evidence/ff-source-reference.json)
holds the same two score values for comparison.

To repeat the dispatcher test separately, return to the project root
with the benchmark environment active, the pinned upstream checkout
available and `package` set to the absolute path of the native package.

```bash
python -I -B bench/workflow.py "$package" ../upstream runs/dispatcher
```

The [dispatcher test](bench/workflow.py) imports the unmodified processing
package's `core/engine.py` directly, without initializing its separate torsion
library builder. It checks binary discovery and version negotiation, then calls
both the subprocess dispatcher and its Python route on TYK2. It checks the
presence of score, decomposition and force field tags, preservation of three
externally ranked poses inserted out of order, and byte equality across routes.
This does not exercise the preparation or CNN layers.
A separate processing integration report covers the Python 3.10
environment. In that report, a private historical record not included in
this release, the native package at `a96d329`
had 170 passes, four failures and six skips on unmodified upstream tests.

The upstream CPU-only score tests independently require the reference pose
and affinity scores, with 0.001 kcal/mol tolerance. They exercise both direct
input and external selection with two poses in intentionally unfavorable
order. The two tests passed on the staged development build (private
historical record, not included in this release). Run against
the staged release with the benchmark Python environment active. Check
which executable the test helper found to prevent a fallback to a local
reference build. Require both cases to pass. The test file belongs to the
pinned upstream checkout, not to this repository.

```sh
(
  set -eu
  cd ../upstream
  export PATH="$package/bin:$PATH"
  selected=$(python -B -c 'from tests.helpers import find_ud2_binary; print(find_ud2_binary())')
  test "$selected" = "$package/bin/ud2"
  python -B -m pytest -p no:cacheprovider -o addopts='' -q tests/test_score_only.py
)
```

The selection key is the SDF title, obtained from `original_name`, then
`molecule_name`, then an empty string. The source filename and the internal
batch identifier are not title substitutes. A selection database with no
matching rows results in zero poses, as confirmed on the reference TYK2
case. The adapter checks that the number returned for each ligand matches
its number of selected rows. An unselected run requires at least one result.

## Mathematical checks

For a targeted check after bootstrap, [`scripts/check-math.sh`](scripts/check-math.sh)
checks the standalone specifications and analyses without the AnTT cache.
Use the [full audit](#full-engineering-audit) for the rejection controls
and executable verdicts. The development workflow and manifest records
describe test builds only.

## License

The project is licensed under the [Apache License, Version 2.0](LICENSE).
The [NOTICE](NOTICE) file credits Uni-Dock and Rattle, lists the files
derived from them and identifies the third-party components used by the
packaged executable and benchmark helpers. The
[third-party notices](THIRD_PARTY_NOTICES) file reproduces the full license
texts for those components with their versions and upstream source paths;
it is included in staged packages and runtime images. The
[vendored notice](.agents/NOTICE) applies only to the files in
`.agents/upstream.lock`. Benchmark inputs, prepared structures and
third-party packages keep their own terms and are not redistributed here.
See the [contributor guide](CONTRIBUTING.md).
