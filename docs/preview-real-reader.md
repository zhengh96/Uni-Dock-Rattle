# Check two recorded CPU searches outside the checkout

Use [preview_real_reader.py](../scripts/preview_real_reader.py) when the
original numerical requests and replies are available for both runs.
With just SDF files use [preview_user.py](preview-user.md). A valid
four-pose result and an accidentally shortened three-pose copy can both
fit a ten-pose limit. The reply declares the actual count independently
of the SDF.

## Inputs and recording

Use a trusted, previously [checked package](preview-runtime.md), a single
prepared ligand and receptor, CPython 3.12 with SQLite deserialization,
PyYAML and RDKit. Place the two trusted reader scripts side by side in a
clean directory. Keep input and output files separate from those scripts.
Before running, record the SHA-256 of each closed DMS file, the final
`input.yaml`, the package manifest and the numerical executable. Preserve
the same package and inputs for both invocations. Use authorized data.

The reader accepts a narrow configuration for an ordinary randomized
`screen` on one CPU. Serialize it once with
`yaml.safe_dump(config, sort_keys=False)` and LF line endings. The two
`Inputs` entries must name the complete ligand and receptor DMS files.
Use absolute paths shared across the runs or identical paths relative to
the respective working directories. Set `Outputs.dir` to `out`, specify
the box, `Settings.search_mode`, `Advanced.seed` and `Advanced.num_pose`.
Use positive chain and Monte Carlo step counts. Omit custom scoring
weights, bias, masks, constraints, external poses and minimization.
Static force-field scores and decomposition are supported.

The normal dispatcher does not save its numerical streams. For a new
recording, use the reviewed [process recorder](../bench/profile_process)
in plain mode between the packaged Python dispatcher and the packaged
`libexec/dock`. Copy it as an executable in the trusted tools directory.
Use absolute paths for `package`, `tools` and `config`. Use a fresh
working directory with the intended interpreter on PATH. Retain process
commands, exit statuses and failed runs independently.

```bash
set -euo pipefail
umask 077
export PANEL_BINARY="$package/libexec/dock" PANEL_MODE=plain
for run in first second; do
  mkdir "$run"
  cp "$config" "$run/input.yaml"
  (
    cd "$run"
    python3.12 -IB - "$package" "$tools/profile_process" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from ud2.cli import main
raise SystemExit(main(["input.yaml"], binary=Path(sys.argv[2])))
PY
  )
done
```

This recording route uses the package's ordinary Python entry point
with one extra child process. Keep uninstrumented package launch checks
and performance comparisons separate. Archive both working directories
with checksums before transfer, including `input.yaml`, `request`,
`response` and `out/`. The streams can contain sensitive molecular data.

## Offline check

Use the original pre-run pins and stable, trusted input paths. The reader
opens paths named by the verified YAML. No engine, source tree or network
access is required. Require exit zero and a complete JSON report.

```bash
python3.12 -IB "$tools/preview_real_reader.py" first second \
  --config-sha256 "$CONFIG_SHA" --ligand-sha256 "$LIGAND_SHA" \
  --receptor-sha256 "$RECEPTOR_SHA" > checked.json
```

The reader requires distinct files with identical bytes for the two
configurations, requests, replies and SDFs. It checks the main DOCK3
search controls and RD3 box against the pinned configuration and ligand
atom count. The existing SQLite and RDKit reader checks molecular
identity, topology, pose order and finite output. The new reader checks
the reply count, each pose's Vina scores, site labels, optional static
energies and all coordinates. Coordinates must agree within 0.00005 Å
plus two binary64 spacings at the returned coordinate. Scores use the
writer's three decimal places. The receptor is identified by its digest.
The reader does not reconstruct the full numerical request body or check
every decomposition term. It cannot prove two executions occurred or
identify the executing package from these files alone. Keep independent
build, execution and transfer records. Coordinated edits to replies and
outputs can evade these consistency checks.

## Exposed regression

On Linux with CPython 3.12.2, PyYAML 6.0.5 and RDKit 2026.09.3, the two
standalone scripts read the first two ordinary blocks of the historical
5d7ff4af capture (a private record, not included in this release), seed
1234567. The retained configuration and input digests came from the existing
capture inventory and workload records. 1G9V, 1S19 and 2BSM passed with respectively
10, 4 and 10 poses per run. Removing the last complete 1S19 pose from
both copies left a valid three-pose prefix under the SDF-only check.
With the retained replies the new reader rejected the pair. Three
additional synthetic tests exposed missed changes to the RMSD threshold,
inner box and decomposition in the initial reader. All 113 checks passed
after correction.

```sh
python3 -B -m pytest -q -p no:cacheprovider \
    tests/test_preview_real_reader.py tests/test_preview_user.py
```

This replay made no new package launch or docking run. It provides no
quality, performance, new-build qualification or CPU coverage estimate.
