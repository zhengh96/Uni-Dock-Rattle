#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source versions.env
root=$(realpath "${RATTLE_ROOT:-../toolchain}")
check_toolchain() {
    python3 -I -B scripts/native_identity.py "$root" --toolchain --expect-revision "$RATTLE_REV" "$@"
}
if [[ -e "$root/rattle/build/rattle" || -L "$root/rattle/build/rattle" ]]; then
    check_toolchain --bootstrap
    exit 0
fi
check_toolchain
test "$(uname -sm)" = "Linux x86_64"
grep -qw avx2 /proc/cpuinfo
(cd "$root/antt" && rustup target add x86_64-unknown-linux-musl)
export JOBS=${JOBS:-2} CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-3} RAYON_NUM_THREADS=${RAYON_NUM_THREADS:-3}
# The bootstrap estimates higher-stage parallelism from nproc. Constrain it in containers
# which expose the host CPU count while granting a smaller CPU and memory quota.
(cd "$root/rattle" && taskset -c "${CPU_LIST:-$(awk '/Cpus_allowed_list/{print $2}' /proc/self/status)}" ./bootstrap.sh)
check_toolchain --bootstrap
