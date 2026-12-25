# Run the precompiled CPU package

Use a Linux x86-64 CPU with AVX2 and a Linux Docker daemon. The runtime
includes the numerical executable, the ud2 launcher and Python dependencies.
It has no Rattle compiler. A Docker save archive for candidate C is available
in the [0.1.0 CPU preview release](https://github.com/zhengh96/Uni-Dock-Rattle/releases/tag/v0.1.0-cpu-preview)
as `unidock-rattle-0.1.0-cpu-preview-image.tar.gz`. Load it locally and use
the resulting image ID. The same image is published at
`docker.io/zhengh96/unidock-rattle:0.1.0-cpu-preview` with manifest digest
`sha256:35eef2485874d701507bc9beb774163e2e6b2ef094d9fa44d51289fa0a0838f0`.
Use the registry tag only after checking the digest in your environment.
The archive was built and run on the dedicated Linux host. Its finite
container audit is disclosed as blocked because generic base-image, Python
and RDKit strings matched the audit vocabulary. The package binding matched
candidate C and the exact private-marker scan was clean. This preview does
not claim that the finite audit passed.

The container installs the locked RDKit wheel and omits its optional
`rdkit/Data/Fonts/Amadeus.ttf` drawing font. The accompanying license note
does not establish redistribution permission. The recipes check the font
digest and remove its entry from the installed file list in the same build
step. Keep the original wheels, build stages and caches private. Review the
remaining dependencies and the base image separately before distribution.

## Run a prepared search

In Bash, set `IMAGE` to the reviewed local image or a previously pulled
digest reference. Start in a fresh directory with `input.yaml` and its
input files. Use relative paths within the directory. Only this directory
should be writable. Run as a non-root user. These commands assume ordinary
Linux bind mounts. For a remapped daemon, grant the mapped container user
access to the dedicated directory and omit the host UID override.

```bash
set -euo pipefail
test "$(id -u)" -ne 0
opts=(--rm --pull=never --network none --read-only --cap-drop ALL
      --security-opt=no-new-privileges --tmpfs /tmp:rw,nosuid,noexec,size=256m
      --user "$(id -u):$(id -g)")
docker run "${opts[@]}" "${IMAGE:?}" --version
docker run "${opts[@]}" --mount "type=bind,src=$PWD,dst=/work" "$IMAGE" input.yaml
```

To use the registry image, set `IMAGE` to
`docker.io/zhengh96/unidock-rattle:0.1.0-cpu-preview` and run
`docker pull --pull=always "$IMAGE"` before the commands above. The GitHub
Release archive remains available for offline loading and digest-pinned use.

Check the exit status, log and requested SDF outputs. Keep separate working
directories for separate runs. No compiler, host Python or GPU is needed.

## Try generated inputs instead

Set `IMAGE` and `opts` as above. From the checkout with GNU coreutils,
set `MANIFEST_SHA256` to the **package** manifest digest in the independent
release record. Use the [portable example](preview-portable.md) scripts
with the interpreter in the runtime. These example scripts run with write
access to the scratch directory, so review them first.

```bash
set -euo pipefail
scratch=$(mktemp -d)
cp --parents examples/portable/run.py examples/portable/check.py examples/tyk2/run.py "$scratch"
cd "$scratch"
demo=("${opts[@]}" --mount "type=bind,src=$PWD,dst=/work" --entrypoint python3 "$IMAGE" -IB)
docker run "${demo[@]}" examples/portable/run.py run /opt/udr result \
  --manifest-sha256 "${MANIFEST_SHA256:?}" > digest
docker run "${demo[@]}" examples/portable/check.py /opt/udr result \
  --manifest-sha256 "$MANIFEST_SHA256" --receipt-sha256 "$(cat digest)" > verified.json
cmp result/receipt.json verified.json
sha256sum result/run-*/out/*.sdf
```

Keep the receipt digest separately. This checks two searches and SDF
readback in the same environment. It establishes no accuracy or speed claim.

## Build a runtime image as a maintainer

This recipe is only for maintainers who already hold the private build
records. An external user cannot generate its context from this tree
alone. [scripts/container_context.py](../scripts/container_context.py)
requires an independently reviewed package, a `wheelhouse` directory and a
sibling `log/dependencies.sha256` listing all 12 offline wheels, and it
accepts only the wheel list whose SHA-256 equals `DEPENDENCIES` in
[scripts/firstcold_wheels.py](../scripts/firstcold_wheels.py). That
wheel snapshot and its guide are private records, not included in this
release, and redistribution of the wheels is blocked pending review.
With those records, export the context as follows and keep its printed
digest separate.

```bash
set -euo pipefail
umask 077
private=$(mktemp -d "${PRIVATE_TMP:?}/runtime.XXXXXXXX")
dest="$private/context"
python3.12 -B -m scripts.container_context "${PACKAGE:?}" "${WHEELHOUSE:?}" "$dest" \
  --manifest-sha256 "${APPROVED_PACKAGE_SHA256:?}" \
  --wheel-manifest-sha256 ae49312e70176387e1c43357e6215412b674e8e13d5a224582a6c5288f4dc6da \
  > "$private/context.sha256"
(cd "$dest" && sha256sum --check --strict SHA256SUMS)
```

Have the printed digest reviewed and set `APPROVED_CONTEXT_SHA256` from
that review, not from this shell.

Start in the project root. Use a trusted local
daemon. The only build context is the exported directory. The recipe is
[containers/runtime/Dockerfile](../containers/runtime/Dockerfile). Its
`Dockerfile.dockerignore` keeps the checkout out of the context. Fetching the fixed
amd64 Python base may require network access. Installation uses only the
four pinned wheels. Use the source commit recorded by the independent
build approval for this package. The label is a maintainer assertion.
The package manifest itself only records file hashes and build type.

```bash
set -euo pipefail
docker build --network=none -f "$PWD/containers/runtime/Dockerfile" \
  --build-arg "CONTEXT_SHA256=${APPROVED_CONTEXT_SHA256:?}" \
  --build-arg "MANIFEST_SHA256=${APPROVED_PACKAGE_SHA256:?}" \
  --build-arg "SOURCE_COMMIT=${APPROVED_SOURCE_COMMIT:?}" \
  --iidfile "$private/runtime.iid" "$dest"
docker image inspect "$(cat "$private/runtime.iid")"
```

## Verify the saved runtime before distribution

Use the independent approval for the source commit, exported context,
package manifest and native program. Record the local image ID at build
time. Follow the [offline audit](container-audit.md) to export the image
to an immutable private archive. Keep the separate audit report even if
it blocks transfer. Run the following command from the maintainer checkout.

```bash
python3.12 -B -m scripts.container_binding image.tar \
  --image-id "$(cat "$private/runtime.iid")" \
  --source-commit "${APPROVED_SOURCE_COMMIT:?}" \
  --context-sha256 "${APPROVED_CONTEXT_SHA256:?}" \
  --manifest-sha256 "${APPROVED_PACKAGE_SHA256:?}" \
  --dock-sha256 "${APPROVED_DOCK_SHA256:?}" > binding.json
```

The reader never runs the image. It accepts the classic Docker 24 layout
of this recipe only. It checks the base layers, launch settings, labels,
the package inventory and all file digests. It rejects links or unexpected
paths in the three added layers, including any change to the package after
installation. The environment digest covers the compact JSON encoding of
the ordered Env array. Other builders or base updates need a new review.

Exit zero requires both `package_matches` and `screen_passed`. Missing
output or a nonzero exit blocks transfer. A matching package can coexist
with a blocked screen. The source and context labels remain assertions.
The check does not reconstruct installed dependencies from wheels, verify
Python import behavior or establish which instructions execute at runtime.

Review every layer, metadata, third-party notices and permissions before
any transfer. Keep the exact image, source and proof receipts together.
The [native build](../README.md#build-the-native-cpu-package) remains
available for independent verification.

## Private historical check

The local rehearsal used the `0ffef7d` package, an amd64 base and a
remapped non-root user. A deliberately incorrect context digest failed
before installation. Two generated searches passed readback. Two separate
Astex 1G9V searches with seed 1234567 each returned ten poses. The SDF
digest on both was
`27ff101d8ebb183d35da7582f2744955f745fa55ee702fb28229721dee46b4fe`.
The data were mounted at runtime. These checks are historical evidence for the
rehearsal package only. They do not qualify the published `v0.1.0-cpu-preview`
package or registry image.
