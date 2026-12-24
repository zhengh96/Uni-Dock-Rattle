#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
checker=$(realpath "${ANTT:-../toolchain/rattle/build/cargo/release/antt}")
for module in kernel physics; do
    (cd "$module" && "$checker" check --no-cache -j 2 specs)
done
for module in analysis roundoff; do
    (cd "$module" && "$checker" check --no-cache -j 2 src)
done
