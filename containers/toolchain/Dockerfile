# Build only from the dedicated two-file export context.
ARG BASE
FROM ${BASE}
ADD payload.tar /opt/toolchain/
ENV PATH="/opt/toolchain/rattle/build:/opt/toolchain/rattle/build/cargo/release:/usr/bin:/bin" HOME="/tmp" ANTT_CACHE_DIR="/tmp/antt"
USER 65534:65534
WORKDIR /tmp
CMD ["rattle", "--help"]
