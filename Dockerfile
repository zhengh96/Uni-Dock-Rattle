# Build the CPU package from this source tree, then copy it into a slim runtime.
# See "Build with Docker" in README.md for a Git checkout or a git archive export.
# The build stage runs the same commands as the native build in README.md:
# the five-stage Rattle bootstrap (scripts/bootstrap.sh) and the release build.
FROM --platform=linux/amd64 ubuntu@sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18 AS base
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        bash binutils ca-certificates coreutils curl g++ gcc git util-linux \
        python3.12 python3.12-venv \
    && rm -rf /var/lib/apt/lists/*
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]

# Pinned Rattle source as a GitHub archive. Replace this stage with
# --build-context rattle-source=DIR, where DIR holds rattle.tar.gz, or set
# RATTLE_URL to a mirror of the same archive. The build stage checks the
# embedded commit and the full Git tree pin whatever the source.
FROM base AS rattle-source
COPY versions.env /versions.env
ARG RATTLE_URL
RUN source /versions.env \
    && proto="=https" \
    && { [ -z "${RATTLE_URL:-}" ] || proto="=http,https"; } \
    && for attempt in 1 2 3 4 5 6; do \
        if curl --proto "$proto" --tlsv1.2 -fsSL --retry 5 --retry-all-errors --connect-timeout 30 \
                -o /rattle.tar.gz "${RATTLE_URL:-https://codeload.github.com/anthropics/rattle/tar.gz/$RATTLE_REV}" \
            && gzip -t /rattle.tar.gz; then \
            exit 0; \
        fi; \
        echo "Rattle download attempt $attempt failed" >&2; \
        rm -f /rattle.tar.gz; \
        sleep $((attempt * 20)); \
    done; \
    exit 1

FROM base AS checked
WORKDIR /src/engine
COPY . .
ARG UNIDOCK_SOURCE_SHA256
RUN python3.12 -I -B scripts/native_identity.py .

FROM base AS build
ENV RUSTUP_HOME=/opt/rustup CARGO_HOME=/opt/cargo PATH=/opt/cargo/bin:/usr/local/bin:/usr/bin:/bin
ARG BAZEL_URL
RUN proto="=https" \
    && { [ -z "${BAZEL_URL:-}" ] || proto="=http,https"; } \
    && curl --proto "$proto" -fsSL --retry 5 --retry-all-errors --connect-timeout 30 \
        -o /usr/local/bin/bazel "${BAZEL_URL:-https://releases.bazel.build/9.3.1/release/bazel-9.3.1-linux-x86_64}" \
    && echo "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c  /usr/local/bin/bazel" | sha256sum -c - \
    && chmod 0755 /usr/local/bin/bazel
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \
        | sh -s -- -y --profile minimal --default-toolchain none
WORKDIR /src/bootstrap
COPY --from=rattle-source /rattle.tar.gz ../rattle.tar.gz
COPY --from=checked /src/engine/versions.env ./
COPY --from=checked /src/engine/scripts/bootstrap.sh /src/engine/scripts/native_identity.py scripts/
# JOBS and CPU_LIST are read by scripts/bootstrap.sh. Raise JOBS on larger hosts.
ARG JOBS=2
# The full Git tree of RATTLE_REV, see docs/native-identity.md. A Git checkout
# of this project leaves UNIDOCK_SOURCE_SHA256 empty and is checked against
# .git. A git archive export needs its pin from native_identity.py --git-pin --archive.
ARG RATTLE_SOURCE_SHA256=4215484eac29d29b5894eae9de0b77c035b684dda4b95a0a1e1a2f0fe964d1cd
# Optional mirrors. PIP_INDEX_URL and RUSTUP_DIST_SERVER default to the official
# sources. Wheels are checked against bench/requirements.lock and rustup checks
# each toolchain component against the channel manifest it downloads.
ARG RUSTUP_DIST_SERVER
RUN source versions.env \
    && gzip -dc ../rattle.tar.gz > ../rattle.tar \
    && rm ../rattle.tar.gz \
    && test "$(git get-tar-commit-id < ../rattle.tar)" = "$RATTLE_REV" \
    && mkdir ../toolchain \
    && tar -xf ../rattle.tar -C ../toolchain --strip-components=1 \
    && rm ../rattle.tar \
    && printf '%s\n' "$RATTLE_REV" > ../toolchain/.revision \
    && python3.12 -I -B scripts/native_identity.py ../toolchain --toolchain --expect-revision "$RATTLE_REV" \
    && rustup toolchain install nightly-2026-08-15 --profile minimal \
    && python3.12 -m venv --without-pip .bootstrap \
    && source .bootstrap/bin/activate \
    && JOBS=$JOBS scripts/bootstrap.sh

WORKDIR /src/engine
COPY --from=checked /src/engine/ ./
ARG UNIDOCK_SOURCE_SHA256
RUN python3.12 -I -B scripts/native_identity.py .
ARG PIP_INDEX_URL
RUN python3.12 -m venv .venv \
    && source .venv/bin/activate \
    && python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r bench/requirements.lock
RUN source .venv/bin/activate \
    && python -B -m scripts.native_pair --release build/release

FROM --platform=linux/amd64 python@sha256:139b4d7d7a59d354cc889099e972f4b3e1652b71ee03209024e74c76660d8ac7 AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY --from=build /src/engine/build/release/ /opt/udr/
COPY --from=build /src/engine/requirements.lock /tmp/requirements.lock
ARG PIP_INDEX_URL
# Omit the drawing font with unresolved redistribution terms in this same layer.
RUN python3 -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.lock \
    && rm /tmp/requirements.lock \
    && cd /usr/local/lib/python3.12/site-packages && echo '675400dc5b1dabb48ece9ca50b281a48fbf6caf683de0b99a2232a130065f641  rdkit/Data/Fonts/Amadeus.ttf' | sha256sum -c - \
    && record=rdkit-2026.9.3.dist-info/RECORD \
    && test "$(grep -c '^rdkit/Data/Fonts/Amadeus\.ttf,' "$record")" = 1 \
    && sed -i '\|^rdkit/Data/Fonts/Amadeus\.ttf,|d' "$record" \
    && rm rdkit/Data/Fonts/Amadeus.ttf
WORKDIR /work
USER 65532:65532
RUN python3 -IB /opt/udr/bin/ud2 --version
ENTRYPOINT ["python3", "-IB", "/opt/udr/bin/ud2"]
CMD ["--help"]
