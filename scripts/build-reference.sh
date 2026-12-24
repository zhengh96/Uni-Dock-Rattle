#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source versions.env
original=${ORIGINAL:-../upstream}
test "$(git -C "$original" rev-parse HEAD)" = "$UNIDOCK_REV"
git -C "$original" diff --quiet HEAD -- unidock/unidock_engine
cmake -S "$original/unidock/unidock_engine" -B build/reference -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DUSE_CUDA=OFF -DUSE_OPENMP=ON \
    -DBUILD_TEST=ON -DBUILD_API=ON -Dpybind11_DIR="$(python3 -m pybind11 --cmakedir)"
cmake --build build/reference --parallel "${JOBS:-3}"
build/reference/bin/ud2 --version
OMP_NUM_THREADS=1 build/reference/test/unit/unit_test
