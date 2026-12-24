#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source versions.env
gate=${1:?expected development, proofs or rattle}
toolchain=${RATTLE_ROOT:-../toolchain}
if [[ $gate == rattle && ! -x "$toolchain/rattle/build/rattle" ]]; then
    echo 'Complete the verified Rattle bootstrap before testing a release.' >&2
    exit 1
fi
python3 -B -m scripts.gradient_binding --check
python3 -B -m scripts.closed_filter_join
mkdir -p build
out=$(mktemp -d "$PWD/build/ci-$gate.XXXXXXXX")
echo "Reports in $out"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
if [[ -e .git ]]; then git rev-parse HEAD > "$out/revision.txt"; fi
if [[ $gate == proofs || $gate == rattle ]]; then
    test "$(realpath "$toolchain")" = "$(realpath ../toolchain)"
    if [[ -e "$toolchain/.git" ]]; then
        test "$(git -C "$toolchain" rev-parse HEAD)" = "$RATTLE_REV"
        git -C "$toolchain" diff --quiet HEAD -- rattle antt x86-model
    else
        test "$(cat "$toolchain/.revision")" = "$RATTLE_REV"
    fi
fi
if [[ $gate == proofs ]]; then
    if [[ ! -x "$toolchain/rattle/build/cargo/release/antt" ]]; then
        (cd "$toolchain/antt" && rustup target add x86_64-unknown-linux-musl)
        (cd "$toolchain/rattle" && source bootstrap/steps.sh && build_antt)
    fi
    unset ANTT
    export ANTT_CACHE_DIR="$out/cache"
    python3 tests/gaussian_operators/check.py > "$out/gaussian-operators.json"
    python3 tests/repulsion_operators/check.py > "$out/repulsion-operators.json"
    python3 tests/switch_operators/check.py > "$out/switch-operators.json"
    python3 scripts/proof_audit.py > "$out/standalone.json"
    python3 -B -m scripts.research audit "$out/standalone.json"
    python3 -m scripts.audit_pair_binding "$out/binding" > "$out/binding.json"
    cmp evidence/pair-binding.json "$out/binding.json"
    python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print({k:v["declarations"] for k,v in d["modules"].items()},len(d["mutations"]),"rejections")' "$out/standalone.json"
    exit 0
fi
upstream=$(realpath "${ORIGINAL:-../upstream}")
if [[ -e "$upstream/.git" ]]; then
    test "$(git -C "$upstream" rev-parse HEAD)" = "$UNIDOCK_REV"
    git -C "$upstream" diff --quiet HEAD -- unidock
fi
export PATH="$(python3 -c 'import sys,os; print(os.path.dirname(sys.executable))'):$PATH"
if [[ $gate == development || $gate == rattle ]]; then
    # Both pytest suites link host-side Rust helpers. Rattle builds the release.
    probe="$out/pytest-link"
    rustc --edition=2024 -o "$probe" - <<< 'fn main() {}' || {
        status=$?
        echo 'Cannot build pytest helpers. Check rustc on PATH and the host linker (cc) and its libraries.' >&2
        exit "$status"
    }
    if [[ ! -s $probe || ! -x $probe ]]; then
        echo 'rustc produced no usable pytest executable. Check the compiler wrapper and build permissions.' >&2
        exit 1
    fi
    rm -- "$probe"
fi
pytest_args=()
if [[ $gate == development && ${GITHUB_ACTIONS:-} == true ]]; then
    # Keep fixtures on the job workspace tmpfs, outside the checkout and
    # uploaded reports. Pytest can erase an existing --basetemp on startup.
    scratch=$(mktemp -d "$(dirname "$PWD")/pt.XXXXXXXX")
    pytest_args+=("--basetemp=$scratch/cases")
fi
python3 -m pytest -q "${pytest_args[@]}" --junitxml="$out/tests.xml"
case "$gate" in
    development)
        export UNIDOCK_DEV_DIALECT="$out"
        python3 scripts/dev_dialect.py "$UNIDOCK_DEV_DIALECT"
        rustc --version | tee "$out/compiler.txt"
        flags=(--edition=2024 -C opt-level=3 -C overflow-checks=yes)
        rustc "${flags[@]}" --test bench/derivatives.rs -o "$out/derivatives"
        "$out/derivatives" | tee "$out/derivatives.txt"
        for name in dev_search dev_numeric dev_fixed; do
            rustc "${flags[@]}" "bench/$name.rs" -o "build/$name"
        done
        python3 -m bench.check_numeric build/dev_numeric "$out/numeric.json"
        python3 scripts/stage.py --development "$out/release"
        ;;
    rattle)
        python3 -m scripts.native_pair --release "$out/release"
        ;;
    *) echo "Unknown test gate $gate" >&2; exit 2 ;;
esac
root=$PWD
(cd "$out" && python3 -I "$root/bench/workflow.py" release "$upstream" dispatcher)
python3 bench/ff_sources.py "$out/release/bin/ud2" "$upstream/unidock/unidock_engine/test/data/ff_minimize/tyk2" \
    "$out/ff-sources"
python3 bench/tyk2.py "$out/release/bin/ud2" "$upstream/unidock/unidock_engine/test/data/ff_minimize/tyk2" \
    "$out/tyk2" --precision binary64 --regression evidence/development-tyk2.json
