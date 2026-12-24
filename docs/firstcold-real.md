# FIRSTCOLD01 · controlled 1G9V repeatability check

Use this procedure only for the approved development preparation of
Astex 1G9V, after separate approval of the frozen
`ce5c65c60f7e9da7be53ae761aba4f13f2b19b90` release build. The original
decision was to run one search twice with one CPU and seed 1234567,
retaining any differences. This case has previously disclosed results.
It cannot establish accuracy, physical validity, speed, blind performance,
formal coverage or independent release qualification.

## Inputs and controlled run

Use a trusted separate controller checkout, a fresh private parent
directory, and a Linux x86-64 host with AVX2 and CPython 3.12 with the
dependencies pinned in [requirements.txt](../requirements.txt): PyYAML
6.0.5 and RDKit 2026.9.3 (the recorded CPython 3.12 Linux x86-64 wheels
also resolved NumPy 2.5.5 and Pillow 13.0.0). Install them in a virtual
environment as in the [runtime setup](preview-runtime.md#use-an-existing-package);
the [runtime guide](preview-runtime.md#repeat-the-installation) lists
SHA-256 hashes for offline wheels. For optional stream capture the parent
must allow execution of the recorder. Use absolute physical paths. Keep the
package, three inputs and attempt outside the controller checkout. Use a
separate, read-only runtime copy and keep the authenticated original
unchanged.

* Set `CONTROL` to the review checkout and `PACKAGE` to the runtime root.
  Set `MANIFEST`, `LAUNCHER` and `DOCK` to the SHA-256 values computed from
  your trusted direct build outputs: `manifest.json`, `bin/ud2` and
  `libexec/dock` of the staged package. The [package digests
  section](first-runtime.md#get-the-package-digests) names the build output
  file and command for each value; do not copy them from a private
  checklist. The tool checks package contents and executable identity. It
  cannot establish a fresh build or verify its proof results from these
  digests.
* Set `INPUTS` to the directory containing only the approved
  `ligand.dms`, `receptor.dms` and `grid.json`. Their digests are fixed in
  [community_astex.py](../scripts/community_astex.py). The helper
  generates the same relative-path YAML in each run. The budget is fast
  mode, 64 chains, 20 proposals, default local limit, five refinement
  steps and up to ten poses. `CPU` selects one available logical CPU.
* Set `HOME`, `TMPDIR` and `PRIVATE_TMP` to directories on a filesystem
  with enough free space. A runtime check needs on the order of hundreds
  of MiB to about 1 GiB, while a full source build needs tens of GiB; see
  [resource needs](../README.md#resource-needs). `PRIVATE_TMP` must be an
  existing private directory. Run from outside the checkout. Store the
  printed receipt digest separately.

## Primary check · two standard launches

```bash
set -euo pipefail
umask 077
outer=$(mktemp -d "${PRIVATE_TMP:?}/real.XXXXXXXX")
cd "$outer"
base=("${CONTROL:?}/scripts/firstcold_real.py" "${PACKAGE:?}" "${INPUTS:?}")
pins=(--manifest-sha256 "${MANIFEST:?}" --launcher-sha256 "${LAUNCHER:?}" --dock-sha256 "${DOCK:?}")
args=("${base[@]}" "$outer/attempt" "${pins[@]}")
taskset -c "${CPU:?}" python3.12 -IB "${args[@]}" >pin 2>run.err
python3.12 -IB "${args[@]}" --receipt-sha256 "$(cat pin)" >verified 2>verify.err
cmp pin verified
cat pin
```

The [controller](../scripts/firstcold_real.py) runs
`python3.12 -IB "$PACKAGE/bin/ud2" input.yaml` twice in separate fresh
directories. It uses isolated Python, single-thread settings and no visible
GPU. The `firstcold-launch-v2` receipt requires two successful exits,
the expected logs and two byte-identical SDFs. The [SDF reader](preview-user.md)
checks ligand identity, atom and bond order, finite coordinates, ordered
scores and a count of 1–10 poses. The primary check rejects unexpected
stream files. It cannot tell whether both SDFs have lost the same final
poses, or independently observe the effective numerical request or child
CPU split. Keep package and inputs quiescent. Verification checks the
complete attempt using the same interpreter and paths without launching
an engine.

Each launch records elapsed wall time and child CPU seconds. Wall time is
measured from just before the child is started through its wait; child CPU
is the difference of `getrusage(RUSAGE_CHILDREN)` user plus system time.
Both include Python interpreter startup, the `bin/ud2` launcher and input
parsing as well as the numerical process; controller startup, package and
input checks, readback, temporary disk use and peak memory are outside the
recorded values. For recorded diagnostics the wrapper also includes
recording overhead.

The controller does not record peak memory. To measure it, run the same
command in a fresh working directory (not a sealed attempt) and read the
kernel's `ru_maxrss`, or use GNU `time -v`:

```bash
# GNU time prints "Maximum resident set size (kbytes)" from ru_maxrss.
/usr/bin/time -v taskset -c "$CPU" python3.12 -IB "$PACKAGE/bin/ud2" input.yaml

# Or collect ru_maxrss from os.wait4 (KiB on Linux).
python3.12 - "$CPU" "$PACKAGE" <<'PY'
import os, shutil, sys

cpu, package = sys.argv[1], sys.argv[2]
pid = os.posix_spawn(shutil.which("taskset") or "taskset",
                     ["taskset", "-c", cpu, "python3.12", "-IB",
                      package + "/bin/ud2", "input.yaml"], os.environ)
_, status, usage = os.wait4(pid, 0)
print("exit", os.waitstatus_to_exitcode(status), "maxrss_kib", usage.ru_maxrss)
PY
```

The receipt's `historical` field records comparisons with the fixed
public Astex 1G9V expectation in
[community_astex.py](../scripts/community_astex.py): the expected SDF
digest (`sdf_equal`) in the standard run, and additionally the earlier
recorded request (`request_equal`) in the recorded run. These comparisons
apply only to the public 1G9V case with the three pinned inputs and
settings; other cases have no historical expected SDF or request. A
mismatch is a retained observation for review, not a general failure
criterion, an accuracy measure or a substitute for the two-run agreement.
The controller's own two-copy comparison cannot tell whether both SDFs
have lost the same final poses; the historical digest is the only
additional SDF cross-check here and applies only to the public 1G9V case.

## Optional diagnostic · two additional recorded launches

This pair adds two searches. Use only under a separate diagnostic budget.
Keep the same shell and independent package pins and a new destination.
The `firstcold-real-v2` recording also requires `--record-streams` for
verification. Use the original path and receipt pin. This reader rejects
v1 receipts because they lack per-launch file digests.

```bash
diagnostic=("${base[@]}" "$outer/recorded" "${pins[@]}" --record-streams)
taskset -c "$CPU" python3.12 -IB "${diagnostic[@]}" >recorded.pin 2>recorded.err
python3.12 -IB "${diagnostic[@]}" --receipt-sha256 "$(cat recorded.pin)" \
    >recorded.verified 2>recorded.verify.err
cmp recorded.pin recorded.verified
cat recorded.pin
python3.12 -IB - <<'PY'
from hashlib import sha256
import json
from pathlib import Path

def checked(folder, pin, schema):
    raw = Path(folder, "receipt.json").read_bytes()
    if sha256(raw).hexdigest() != Path(pin).read_text().strip():
        raise SystemExit("receipt digest changed")
    report = json.loads(raw)
    if report["schema"] != schema:
        raise SystemExit("unexpected receipt type")
    return report

a = checked("attempt", "pin", "firstcold-launch-v2")
b = checked("recorded", "recorded.pin", "firstcold-real-v2")
if any(a[k] != b[k] for k in ("pins", "inputs", "config", "cpu")):
    raise SystemExit("different package, inputs, configuration or CPU")
same = {k: a["output"][k] == b["output"][k] for k in ("count", "sdf_sha256", "poses")}
print(json.dumps(same, sort_keys=True))
if not all(same.values()):
    raise SystemExit("retain both attempts for review")
PY
```

The diagnostic calls the package's `ud2.cli.main` using a pinned
[plain process recorder](../bench/profile_process) in front of its
numerical executable. It bypasses the launcher and preserves the two
requests, replies and recorder logs in the separate attempt.

## Acceptance and limitations

After each successful exit, the controller verifies the run directory and
writes a separate `one.json` or `two.json` with the input, log and SDF
hashes. Recorded runs also include raw request, response and usage log
hashes. The first record is closed before the second launch. The controller
retains the original hashes in memory. Both final and offline checks compare
the run files with their individual records and the combined receipt. Keep
the final receipt pin independently. The procedure assumes a trusted
controller and stable files while reading. It cannot detect a transient
change restored between observations or establish authenticity if every
record and its external pin are replaced together.

For the recorded pair, require two successful dispatcher exits and the expected logs. The
[paired reader](preview-real-reader.md) compares actual requests, replies
and SDF bytes, principal DOCK3 controls and box, ligand identity, count,
coordinates and finite scores. It does not independently reconstruct
the full request or recompute energies. Check both fields under
`receipt.json` → `historical`. The request comparison uses the
[earlier recorded request](../scripts/preview_consume02_audit.py).
A changed request requires review before claiming matched input.
A changed historical SDF is a retained observation. Neither difference
alone prevents assessment of repeatability within this pair.

Keep each run's raw files, counts, scores and hashes private. The diagnostic
pair's wall time and child CPU usage include recording costs. Only the
recorder observes numerical process usage. No timing comparison is intended.
A failed launch stops the sequence. Preserve `failure.json`,
the partial files and external error logs. Argument errors, path refusal,
abrupt termination or storage failures may leave only external logs.
Never reuse an attempt directory or substitute a successful retry.

## Development evidence

The three approved input hashes were confirmed read-only. No real
search was run in this controller test. On Linux, 154 checks passed at
`b434eb6a`. The primary path used the actual `bin/ud2` source in a fixture
with a synthetic dispatcher and numerical process and a stand-in for ELF
parsing. Cross-mode receipts and unexpected stream files were rejected.
The actual recorder and readback handled a two-pose
fixture, a historical SDF difference, matching invalid headers and
replies, a failed first process, timeout and a rehashed false claim.
At `a3b83705`, a synthetic second launch could overwrite the first SDF
in either mode or overwrite the first recorded request or reply. All four
final comparisons passed. The new checks reject these rewrites and two
offline inconsistencies with recomputed receipt and checkpoint hashes.

```bash
python3.12 -B -m pytest -q -p no:cacheprovider tests/test_firstcold_real.py \
  tests/test_preview_real_reader.py tests/test_preview_user.py tests/test_community_astex.py
```
