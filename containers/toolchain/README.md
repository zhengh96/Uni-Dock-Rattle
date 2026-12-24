# Prebuilt Rattle for isolated Linux development

This image supplies the compiler and a separate AnTT checker for the
[engine](../../README.md). It removes the need to repeat the compiler's
five-stage bootstrap on each build host. It still requires authenticated
source, the engine's build dependencies and fresh proofs. Use Linux amd64
with AVX2. Keep the artifact internal pending rights and provenance review.

## Trust boundary

The official source is `3237c1496bb7566637d2bacf51c67d8c984d4e56`.
[Source identity](../../docs/native-identity.md) defines the full and deployed
inventory digests. The exporter verifies the source and three independent
regular compiler files against the same fixed SHA-256. Each executable is
copied from its own original path. Equality of these files cannot prove
how they were built. Retain the original bootstrap log separately.
The compiler embeds AnTT. Replacing the standalone checker leaves the
compiler and its trust boundary unchanged.

The historical standalone AnTT contains local paths. Never publish or
patch it. [checker.py](checker.py) rebuilds just this tool using the official
allocator substitution and musl wrapper, a clean Cargo home and target,
and path remapping. It checks both lock digests and reconstructs an offline
source directory from the 21 archives named by the original lock. Rust's
build stamp includes compiler flags. A different build directory may yield
a different SHA-256. Review each new binary and pin it independently.

[export.py](export.py) rejects unexpected identities, common embedded
local path prefixes and dynamic dependencies. The scan is a precaution.
Review the remaining strings, package provenance and runtime image
independently. The image contains 442 distinct upstream notice files from
the full Git tree, including the mathlib notices omitted by the deployed
source export, and the matching license files found in the locked crates.
The original Agda license symlink refers to an included file. Start at
`/opt/toolchain/notices/upstream/LICENSE` and its sibling `NOTICE`.
The pinned tree records Apache-2.0 for upstream originals and points to
additional terms in Rattle, AnTT, mathlib and the x86 model.
Check the rights inventory (private record, not included in this release) and review the
complete Rust, musl, allocator, linked component and base image notices
before any redistribution. This procedure grants no distribution approval.

## Build once on a reviewed producer

Use Bash and Python 3.12 at the engine root. Set `ROOT` to the authenticated
bootstrapped source and `UPSTREAM` to the full upstream Git checkout.
Use a quiet, read-only source during export. For an exported tree set
`RATTLE_SOURCE_SHA256` to the independently reviewed inventory digest
before the first command. Set `ARCHIVES` to the directory of individual
Cargo `.crate` archives. Put the direct binaries of nightly 2026-08-15 on
PATH with the x86_64 musl target installed. Choose fresh, private absolute
paths for `NOTICES`, `FRESH_BUILD` and `CONTEXT`. Keep these outside
the source and use no spaces in the build path.

```bash
set -euo pipefail
umask 077
. versions.env
python3 -I -B scripts/native_identity.py --toolchain --expect-revision "$RATTLE_REV" --bootstrap "$ROOT"
git -C "$UPSTREAM" archive --format=tar "$RATTLE_REV" \
    ':(glob)**/LICENSE*' ':(glob)**/NOTICE*' ':(glob)**/COPYING*' \
    ':(glob)**/UNLICENSE*' ':(glob)**/COPYRIGHT*' ':(glob)**/AUTHORS*' > "$NOTICES"
python3 -I -B containers/toolchain/checker.py "$ROOT" "$ARCHIVES" "$FRESH_BUILD"
CHECKER="$FRESH_BUILD/target/x86_64-unknown-linux-musl/release/antt"
```

Retain the binary, review the provenance and set `CHECKER_PIN` from that
review. GNU readelf is needed on the producer. The context contains only
the Dockerfile and a normalized payload archive. For the historical export
the command is

```bash
export RATTLE_SOURCE_SHA256=e3e063ccfa37835c4947184a8970992b4ee4e125cea432ab60cc21c198fd2057
python3 -B -m containers.toolchain.export "$ROOT" "$ARCHIVES" "$NOTICES" "$CHECKER" "$CONTEXT" \
    --checker-sha256 "$CHECKER_PIN"
```

For a full clean Git tree omit the environment assignment. Save the printed
checksum-list digest as `SUMS` outside the context. Set `CPU` to one
assigned logical core, `TAG` to a fresh `udr-local:compiler-*` tag and
`BASE` to the independently checked local Ubuntu 24.04 image ID. Use the
local Docker 24 legacy builder. No build stage runs a shell.

```bash
set -euo pipefail
: "${BASE:?use the local Ubuntu 24.04 image ID}" "${CONTEXT:?set CONTEXT}" "${TAG:?set a fresh local compiler tag}" "${CPU:?set CPU}"
[[ $TAG =~ ^udr-local:compiler-[a-zA-Z0-9_.-]+$ ]]
[[ $CPU =~ ^[0-9]+$ ]]
test "$(docker image inspect ubuntu:24.04 --format '{{.Id}} {{.Architecture}}')" = "$BASE amd64"
test "$(docker image ls -q --filter "reference=$TAG")" = ""
test "$(find "$CONTEXT" -mindepth 1 -maxdepth 1 -printf '%f\n' | LC_ALL=C sort)" = $'Dockerfile\npayload.tar'
DOCKER_BUILDKIT=0 docker build --network=none --pull=false --cpuset-cpus "$CPU" \
  --build-arg "BASE=$BASE" --tag "$TAG" "$CONTEXT"
IMAGE=$(docker image inspect "$TAG" --format '{{.Id}}')
test "$(docker image inspect "$IMAGE" --format '{{.Config.User}}')" = '65534:65534'
docker image inspect "$BASE" "$IMAGE" | python3 -c '
import json, sys
base, image = json.load(sys.stdin)
if image["RootFS"]["Layers"][:-1] != base["RootFS"]["Layers"]:
    raise SystemExit("unexpected base or extra payload layers")
'
printf '%s\n' "$IMAGE"
```

Record the full local image ID, Dockerfile and payload digests and both tool
pins before handing off. No repository history, source worktree, Rust
toolchain, dependency cache, proof cache or job output belongs in the
image.

## Receiver

### Install with one command

Use the engine root, Python 3.12, Linux amd64 with AVX2, and a local
Docker daemon at `/var/run/docker.sock`. Obtain the full local image ID
(`sha256:` followed by 64 lowercase hex digits), the checksum-list digest
and the checker digest from an independent review. Use bare 64-digit
lowercase SHA-256 for the two digests. Do not derive them from the image
being accepted. Prepare a fresh, quiet checkout of the pinned Rattle
revision at `../toolchain`. A [source export](../../docs/native-identity.md)
also requires its independently supplied `RATTLE_SOURCE_SHA256`.

```bash
python3.12 -B -m containers.toolchain.install \
    --image "$IMAGE" --sums "$SUMS" --checker-sha256 "$CHECKER_PIN"
```

The container uses the lowest numbered logical CPU in the caller's
affinity. Use `--cpu N` to select a single other allowed CPU. Use
`--root PATH` for a different source directory when testing in isolation.
The engine's Bazel checkout layout still requires the default sibling.
Keep the installation path free of symbolic links. Existing or dangling
`rattle/build` paths cause failure. Authenticated upstream source links
are part of the inventory. Ensure space for both a temporary transfer
and four separate executables, about 800 MB in this trial.

The installer uses a read-only, nonroot container with no network,
host mount or pull. It checks the CPU, identity, capability, network
interface and root mount settings, the external checksum list, the full
file roster and the individual tool pins. It invokes the pinned checker
with `--version` and compiler with `--help`. A nonzero exit invalidates
even a complete transfer. The host accepts exactly the two metadata
records and four regular executable members in the requested order.
Only the four executables are installed. Each comes from its own
archive entry and is checked again before publication.

The host checks the origin against the pinned revision and approved
source inventories. The producer and receiver may use different approved
selections of that revision. Both identities appear in the successful
JSON receipt. The additional 43-file crate notice digest is computed
from the reviewed checksum list below using the same sorted JSON map
as the upstream notices, stripping the prefix `notices/crates/`.
Any change to this inventory needs independent review.

Preserve the exit status and JSON output. A failed attempt with a
remaining build directory requires a new destination. The command
never runs bootstrap, compiles the engine, proves a kernel or authorizes
redistribution. A successful receipt records prebuilt reuse under the
trusted image and local daemon assumptions. It cannot establish how the
three matching compiler binaries were originally built.

### Manual alternative and offline check setup

Use this route **instead** of the installer on a fresh tree. For the
offline checks after automated installation, define `run` and the other
shell variables below and skip the manual extraction.

Use the exact local `IMAGE` ID and the external `SUMS` and `CHECKER_PIN`
digests. The following commands also define the isolated runtime for
the checks below.

```bash
set -euo pipefail
: "${IMAGE:?set IMAGE to the reviewed local image ID}" "${CPU:?set CPU}" "${SUMS:?set the external checksum-list pin}"
COMPILER_PIN=f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0
[[ $IMAGE =~ ^sha256:[0-9a-f]{64}$ && $SUMS =~ ^[0-9a-f]{64}$ && $CPU =~ ^[0-9]+$ ]]
[[ $CHECKER_PIN =~ ^[0-9a-f]{64}$ ]]
run=(docker run --rm --pull=never --network=none --cpuset-cpus="$CPU"
    --user 65534:65534 --read-only --cap-drop=ALL --security-opt=no-new-privileges
    --tmpfs /tmp:rw,nosuid,nodev,size=768m --pids-limit=64)
"${run[@]}" "$IMAGE" nice -n 19 bash -euc '
    cd /opt/toolchain
    printf "%s  SHA256SUMS\n" "$1" | sha256sum -c -
    sha256sum -c --quiet SHA256SUMS
    for name in stage4/rattle stage5/rattle rattle; do
        printf "%s  rattle/build/%s\n" "$2" "$name" | sha256sum -c -
    done
    printf "%s  rattle/build/cargo/release/antt\n" "$3" | sha256sum -c -
    cat origin.json
    grep -E "Cpus_allowed_list|CapEff|NoNewPrivs" /proc/self/status
    id
    test ! -e /dev/nvidiactl
    antt --version
' _ "$SUMS" "$COMPILER_PIN" "$CHECKER_PIN"
```

Set `FRESH` to a verified **new** source checkout at `../toolchain`, the
sibling required by [MODULE.bazel](../../MODULE.bazel). The source tree
must have no prior `rattle/build`. For a source export retain the matching
independent `RATTLE_SOURCE_SHA256` as above.

```bash
set -euo pipefail
test "$(realpath "$FRESH")" = "$(realpath ../toolchain)"
test -d "$FRESH/rattle"
test ! -L "$FRESH/rattle"
test ! -e "$FRESH/rattle/build"
test ! -L "$FRESH/rattle/build"
. versions.env
python3 -I -B scripts/native_identity.py --toolchain --expect-revision "$RATTLE_REV" "$FRESH"
mkdir "$FRESH/rattle/build"
"${run[@]}" "$IMAGE" nice -n 19 tar -C /opt/toolchain/rattle/build -cf - \
    stage4/rattle stage5/rattle rattle cargo/release/antt \
    | tar --no-same-owner -xf - -C "$FRESH/rattle/build"
(
    cd "$FRESH/rattle/build"
    for name in stage4/rattle stage5/rattle rattle; do
        printf '%s  %s\n' "$COMPILER_PIN" "$name"
    done
    printf '%s  cargo/release/antt\n' "$CHECKER_PIN"
) | (cd "$FRESH/rattle/build" && sha256sum -c -)
test -x "$FRESH/rattle/build/rattle"
test -x "$FRESH/rattle/build/cargo/release/antt"
RATTLE_ROOT="$FRESH" scripts/bootstrap.sh
```

With all four checks successful [bootstrap.sh](../../scripts/bootstrap.sh)
takes its existing-compiler branch. A failed installation needs a fresh
destination. Never manufacture the two stage outputs from one file.

For a full engine build follow the [native instructions](../../README.md).
Provision Bazel 9.3.1, rules_rust 0.74.0, nightly 2026-08-15 components,
C/C++ tools and all resolved Bazel archives and Cargo dependencies
separately. The upstream AnTT build and any checker target built by Bazel
can have different identities. Keep the required Python evaluation
environment separate. The tool image alone cannot execute an offline
engine build. For a producer starting without an authenticated compiler
use [scripts/bootstrap.sh](../../scripts/bootstrap.sh) on a fresh verified
checkout and retain the stage comparison and all dependency evidence.

The recipient can run `scripts/ci.sh proofs` and
`python3 -B -m scripts.native_pair --release build/release` from a clean
engine checkout with those dependencies. The proof gate checks the
standalone AnTT at the extracted path. The native driver selects
`@rattle//:bootstrapped` and checks the original stage digests. The
pinned `rattle/BUILD.bazel` gives this target only `build/rattle`.
Report this route as **prebuilt reuse**. The separate
[first source build](../../docs/preview-first-check.md) protocol requires
an absent build directory at preflight and its own bootstrap evidence.

## Offline checks against the engine source

Use the verified checkout as `ROOT` and an unused absolute path as
`WORK`. This copies only the contact kernel and needed upstream source
into a disposable test input. The read-only mount requires a local daemon.

```bash
set -euo pipefail
umask 077
: "${ROOT:?set ROOT to the verified Rattle source tree}"
: "${WORK:?set WORK to a new directory for this check}"
mkdir "$WORK"
input="$WORK/input"
mkdir -p "$input/project" "$input/toolchain/antt/lib/native" "$input/toolchain/rattle/logic/semantics"
cp -RL kernel "$input/project/kernel"
cp -R "$input/project/kernel" "$input/project/inclusive"
file="$input/project/inclusive/specs/Lib.antt"
test "$(grep -Fc 'contact dx dy dz = ltb' "$file")" = 1
sed -i 's/contact dx dy dz = ltb/contact dx dy dz = leb/' "$file"
for suffix in "" /native; do
  dir=antt/lib$suffix
  cp -RL "$ROOT/$dir/src" "$ROOT/$dir/antt-project.json" "$input/toolchain/$dir/"
done
cp -RL "$ROOT/rattle/logic/semantics/integers" "$input/toolchain/rattle/logic/semantics/"
ln -s ../antt "$input/toolchain/rattle/antt"
cp -RL "$ROOT/rattle/library/core/src" "$input/core"
chmod -R a+rX "$input"
test "$(realpath "$WORK/input")" = "$WORK/input"
check=("${run[@]}" --mount "type=bind,src=$WORK/input,dst=/input,readonly" "$IMAGE" nice -n 19)
"${check[@]}" bash -euc '
    cd /tmp
    rattle interface --threads 1 --crate-name core --library-crates core \
        --output core.rti --codegen-output core.rtc /input/core/lib.rt
    opts=(--threads 1 --crate-name contact --interface core.rti --codegen-interface core.rtc)
    src=/input/project/kernel/src/lib.rt
    rattle interface "${opts[@]}" --output contact.rti --codegen-output contact.rtc "$src"
    rattle bodies "${opts[@]}" --output contact.rtb --export-output contact.rtg "$src"
    test -s contact.rti
    test -s contact.rtb
    sha256sum core.rti core.rtc contact.rti contact.rtc contact.rtb contact.rtg
' > "$WORK/compile.sha256"
for name in kernel inclusive; do
    status=0
    "${check[@]}" bash -euc 'cd /input/project/"$1"
        exec antt report --no-cache specs/Lib.antt' _ "$name" \
        > "$WORK/$name.json" 2> "$WORK/$name.stderr" || status=$?
    printf '%s\n' "$status" > "$WORK/$name.exit"
done
python3 -B - "$WORK" <<'PY'
import json, sys
from pathlib import Path
folder = Path(sys.argv[1])
for trial, code, verdict in (("kernel", 0, "accepted"), ("inclusive", 1, "rejected:user")):
    if int((folder/f"{trial}.exit").read_text()) != code:
        raise SystemExit(f"unexpected {trial} exit, inspect stderr")
    report = json.loads((folder/f"{trial}.json").read_bytes())
    trust = report["trust"]
    if (report["module"] != "Contact" or report["verdict"] != verdict or
            report["caught"] or report["stopped"] or any(report["holes"].values()) or
            trust["assumed"] or trust["on_trust"] or trust["on_trust_elsewhere"] or
            trust["cached_with_natives"] or trust["native_warnings"] or
            trust["native_extensions"] != ["nat"] or
            not report["elaborated_this_run"] or report["reused_declarations"] or
            not report["modules"] or any(not m["kernel_checked"] or not m["elaborated_this_run"]
            or m["reused_declarations"] for m in report["modules"])):
        raise SystemExit("incomplete check or unexpected verdict")
    rows = report["declarations"]
    endpoint, = [d for d in rows if d["name"] == "strict_endpoint"]
    if code == 0:
        if any(d["status"] != "admitted" or not d["kernel_checked"] for d in rows):
            raise SystemExit("unchecked declaration")
    elif (endpoint["status"] != "rejected" or endpoint["depends_on_unadmitted"] or
          [e["kind"] for e in endpoint["errors"]] != ["TypeMismatch"]):
        raise SystemExit("missing direct rejection of the inclusive cutoff")
    print(trial, verdict, len(rows), len(report["modules"]))
PY
```

Preserve stdout, stderr, the summaries and the two full JSON reports.
The file-mode checker runs serially. Its report omits the process exit
status, so save the status separately and require both the expected
code and the matching verdict. The kernel uses the `nat` native extension.
The interface and MIR body checks exercise the actual `contact` crate
and its dependency on `core`. They do not link a program or certify its
contracts. The independent AnTT checks concern the standalone mathematical
specification. The altered inclusive cutoff must fail directly at
`Contact.strict_endpoint`. A parse failure, missing module or unrun test
cannot satisfy this check.

The host-side regression with synthetic files is
`python3.12 -B -m pytest -q tests/test_container_toolchain.py tests/test_toolchain_install.py`.

## Isolated development result

This section and the next are private historical records, not included
in this release. The tool image, payload, receipts and evidence manifests
they cite are not in this tree, and no tool image has passed acceptance
for the current tree. Read them as a history of earlier rehearsals.

The internal Linux amd64 check used engine sources at `8d8b12d3`, the
47,652-entry deployed upstream export and one logical CPU. The local
Docker 24.0.9 image had the original Ubuntu layer and one additional
layer. Docker reported 477,402,451 bytes. The following SHA-256 values
identify this run. A rebuild can produce a different checker and image
ID. Review those artifacts separately.

| Artifact | SHA-256 |
| --- | --- |
| Local Ubuntu 24.04 base image ID | `6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969` |
| Each compiler stage 4, 5 and final | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Remapped AnTT | `bb0c5b4abcf24f81db8ca864a9546aea702880bd04971b726cd3e616b5e63ce5` |
| Payload archive | `81ea3653d0bca3fbf656e4909e5247a5a168c10495cd651a6c07fc2876ae236f` |
| Payload checksum list | `d7bf502ead17d758094267ac8f1fe0c7fd46d106a4d4529c67d6f56071d6109c` |
| Local tool image ID | `2b519583c4fa2d2f13d1b35ed7e56d1a7989b0a60c71a918d1d216c16fbae821` |
| Six-line compiler output checksum file | `2390e80883c553dbdbe14c823ad3168c9009c7cf7bdf1e92c43c8c1e8cf718f2` |

The export negative control rejected the historical checker for local
paths. The first offline Cargo attempt failed because the allocator
package imports `allocator.rs` and `memory.rs` from its parent. After
adding the two upstream modules, the frozen build resumed in the same
private directory. A separate fresh preparation matched all 3,470
input files and their executable bits before invoking Cargo. That second
preparation stopped there. The standalone build ID changed. No Cargo
state was exported. Seventeen packaging tests passed.

The isolated receiver verified a fresh source export before installation
and checked all four executables after extraction. The existing compiler
branch of `scripts/bootstrap.sh` exited 0 and returned the source digest
and compiler pin above. The runtime had UID 65534, no effective
capabilities, a read-only root filesystem and no network. Three runs
returned the same six compiler output hashes. The first AnTT invocation
used a directory-only option on a file and exited 2. A second reader
expected a directory-only JSON field. Neither attempt counted as a pass.
The corrected commands above accepted all 60 contact declarations and
checked all 47 imported modules without cache. The inclusive mutation
exited 1 with a direct `TypeMismatch` at `strict_endpoint`. Other skipped
declarations supplied no negative evidence.

No engine-wide Bazel build, Rattle verdict, docking, performance claim
or second-host installation is covered by this check.

## Installer replay

At `7fa726a5`, 59 synthetic packaging and installation tests passed on
Linux. An earlier reader accepted a surplus entry with a license-like
name when supplied a correspondingly changed checksum list. The pinned
crate notice inventory now rejects that case.

Using the tool image and deployed source identity above, the installer
rejected a wrong checksum-list digest and a wrong checker digest with
exit 2 before publishing any build. It installed the reviewed tools
on the same fresh source with exit 0. A second installation returned
2 and retained the four distinct executable files. An independent
`native_identity.py --toolchain --bootstrap` check confirmed the source
and compiler digests. The checker matched its separate digest. The
JSON receipt and installed files matched a preliminary installation
made on another fresh export before the crate notice fix. Only the
deployed inventory was exercised on this host. The private evidence
manifest, not included in this release, has SHA-256
`7108dde285cf92c046405d71c79de3d2a11dbd9696e08506797ae7f49d8e1950`.
