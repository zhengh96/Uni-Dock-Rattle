#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
src=${ORIGINAL:-../upstream}/unidock/unidock_engine
cpu=${REFERENCE_BUILD:-build/reference}/src/CMakeFiles/ud_lib.dir/cpu
mkdir -p build
"${CXX:-c++}" -std=c++17 -O2 -fopenmp -DUSE_CUDA=0 -DUSE_OPENMP=1 -DReal=float -DFuncScope= \
    -I"$src/include" -I"$src/src" bench/reference_gradient.cpp \
    "$cpu"/{score_cpu,common_cpu}.cpp.o -o build/probe-reference
build/probe-reference
