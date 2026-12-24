# Build for linux/amd64 with -f Dockerfile and a separate, reviewed
# scripts.container_context export. Never use the source tree as context.
FROM python@sha256:139b4d7d7a59d354cc889099e972f4b3e1652b71ee03209024e74c76660d8ac7 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

FROM base AS install
WORKDIR /input
COPY SHA256SUMS requirements.lock ./
COPY wheelhouse/ wheelhouse/
COPY package/ package/
ARG CONTEXT_SHA256
ARG MANIFEST_SHA256
ARG SOURCE_COMMIT
# Omit the drawing font with unresolved redistribution terms before copying /site.
RUN set -eu; \
    test "$(uname -m)" = x86_64; \
    python3 -IB -c 'import re, sys; sys.exit(not all(re.fullmatch("[0-9a-f]{%d}" % n, arg) for n, arg in zip((64,64,40),sys.argv[1:],strict=True)))' \
        "$CONTEXT_SHA256" "$MANIFEST_SHA256" "$SOURCE_COMMIT"; \
    printf '%s  SHA256SUMS\n%s  package/manifest.json\n' "$CONTEXT_SHA256" "$MANIFEST_SHA256" | sha256sum -c -; \
    sha256sum -c --strict SHA256SUMS; \
    test "$(find . -mindepth 1 ! -type d | wc -l)" = 32; \
    for name in LICENSE NOTICE THIRD_PARTY_NOTICES; do test -s "package/$name"; done; \
    test -z "$(find . -type l -print -quit)"; \
    test -z "$(find package -type d ! -perm 0755 -print -quit)"; \
    test -z "$(find package -type f ! -path package/libexec/dock ! -path package/bin/ud2 ! -perm 0644 -print -quit)"; \
    for program in package/bin/ud2 package/libexec/dock; do test "$(stat -c %a "$program")" = 755; done; \
    python3 -IB -m pip install --disable-pip-version-check --no-cache-dir --no-index \
       --only-binary=:all: --require-hashes --no-compile --find-links=wheelhouse \
       --target=/site -r requirements.lock \
    && cd /site && echo '675400dc5b1dabb48ece9ca50b281a48fbf6caf683de0b99a2232a130065f641  rdkit/Data/Fonts/Amadeus.ttf' | sha256sum -c - \
    && record=rdkit-2026.9.3.dist-info/RECORD \
    && test "$(grep -c '^rdkit/Data/Fonts/Amadeus\.ttf,' "$record")" = 1 \
    && sed -i '\|^rdkit/Data/Fonts/Amadeus\.ttf,|d' "$record" \
    && rm rdkit/Data/Fonts/Amadeus.ttf

FROM base AS runtime
ARG CONTEXT_SHA256
ARG MANIFEST_SHA256
ARG SOURCE_COMMIT
LABEL org.opencontainers.image.title="Uni-Dock-Rattle CPU" \
      org.opencontainers.image.revision="$SOURCE_COMMIT" \
      org.unidock.manifest.sha256="$MANIFEST_SHA256" \
      org.unidock.context.sha256="$CONTEXT_SHA256"
COPY --from=install /site/ /usr/local/lib/python3.12/site-packages/
COPY --from=install /input/package/ /opt/udr/
WORKDIR /work
USER 65532:65532
RUN test -x /opt/udr/libexec/dock && python3 -IB /opt/udr/bin/ud2 --version
ENTRYPOINT ["python3", "-IB", "/opt/udr/bin/ud2"]
CMD ["--help"]
