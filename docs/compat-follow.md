# Boolean switches for CPU docking in YAML

Verified Rattle CPU time share is **unmeasured** for this host change.
Use `true` or `false` for new configurations. The CPU CLI also accepts
`y/n`, `yes/no` and `on/off`. Each word can be lowercase, uppercase or
capitalized. Quoting the value preserves this rule. Numeric switches
such as `0` and `1`, irregular case such as `tRuE`, and empty values fail
before numerical execution.

The previous host rejected `Advanced.randomize: n` and ran a search for
`Advanced.randomize: 0`. Upstream did the reverse. For `Settings.constraint_docking`
and `Advanced.randomize`, an accepted switch can determine whether a
screening run randomizes the initial pose. The CPU CLI disables that
randomization when the constraint switch is true.

The six reads below match `parse_config` in
`unidock/unidock_engine/src/config/parse.cpp` at upstream
`bd2c5a876ac95e2047f53b2faf5c34325614fa6e`. See the same tree's
`lib/yaml-cpp/convert.cpp` lines 22–70 for the spelling rules.
The [CLI loader](../ud2/cli.py) applies the rule only at a boolean
option. A path sharing the scalar `N` remains the filename `N`.
The existing tag restrictions still apply. The Python API, global
PyYAML behavior and numerical kernels are unchanged. The CPU reader
validates `use_grid` without enabling CUDA receptor maps.

## Exposed compatibility controls

Each line includes the plain `true` and `false` controls in addition to
the listed values. Change one key at a time, keeping the YAML text
intact. The last two columns give the upstream outcomes.

| Field | Task | Other accepted values | Rejected values |
| --- | --- | --- | --- |
| `Settings.angular_hbond` | score | `y`, `n`, `Y`, `N`, `'n'`, `!!bool y`, `!!int N` | `tRuE`, `0`, `1`, `'1'`, `oN` |
| `Advanced.randomize` | screen | `Y`, `n` | `YeS`, `0` |
| `Settings.constraint_docking` | screen | `y`, `N` | `fAlSe`, `1` |
| `Advanced.tor_lib` | score | `Y`, `n` | `oFF`, `1` |
| `Settings.decomp` | score | `y`, `N` | `fALSe`, `0` |
| `Advanced.use_grid` | score | `y`, `N` | `yES`, `0` |

Each of the three executables accepted 29 of the 44 requests. Pairing
by the actual request identified 15 wrong rejections and 15 wrong
acceptances on host `46c73b8`. Host `1cf33b0` agreed with all 44
reference decisions. Invalid requests exited 1 upstream and 2 on
the corrected host. Every success wrote one 35-atom pose. No rejection
wrote an SDF. The 14 requests valid on both the old host and the
reference retained identical SDF bytes between host versions.

For every accepted abbreviation on the reference and corrected host,
the SDF matched that executable's full-word control byte for byte.
In the screening cases the two controls were distinguishable.

| Single field varied | Reference score | Candidate score |
| --- | ---: | ---: |
| `randomize: true` or `Y` | 0.510 | 127.520 |
| `randomize: false` or `n` | −5.419 | −5.465 |
| `constraint_docking: true` or `y` | −3.985 | −3.985 |
| `constraint_docking: false` or `N` | 0.510 | 127.520 |

The large discrepancy in `vina_pose_score` (kcal/mol) for the two
randomized control settings was already present with full words.
These are different engines operating at a deliberately tiny search
budget. No cause is established here. In the fixed-pose controls
only the decomposition switch changed SDF bytes. The
[focused tests](../tests/test_compat_follow.py) also inspect the
search header and angular flag in the RD3 request. This is a parser
regression on a previously exposed fixture with known receptor
labelling errors. It supplies no quality, equivalence or speed estimate.

## Reproduction

Use Linux x86-64, one CPU, Python 3.12.2, PyYAML 6.0.5 and RDKit
2026.09.3. Use the [two TYK2 inputs](community-tyk2.md) and the
[previously identified binaries](real-scalars.md). The upstream CPU
0.4.8 executable had SHA-256
`3df4b6115c30e32d81e22fbe359d52af5cffb65965d6b8034474cc3cd597ed56`.
The candidate used separate copies of the two host revisions' `bin/ud2`
and `ud2/`, each paired with the same historical Rattle dock in
`libexec/dock`, SHA-256
`47cbcc985f2107c3bbf598e0c3922b49cd7591fc941d750bed0ad7b2eb657308`.
These are isolated host controls, without a new native build.

Replace the path placeholders with absolute paths. Use one fresh
directory per call. Set the task per table and **replace** any existing
key under test to avoid duplicate-key behavior.

```yaml
Inputs:
  ligand_dms_full: /path/to/ligand_ejm42_enriched.dms
  receptor_dms_full: /path/to/receptor_enriched.dms
Outputs: {dir: poses}
Hardware: {ncpu: 1}
Settings:
  task: screen
  search_mode: free
  center_x: -4.5569
  center_y: 25.1376
  center_z: -30.5847
  size_x: 30
  size_y: 30
  size_z: 30
  decomp: true
Advanced:
  seed: 9996
  ff_minimize_steps: 0
  exhaustiveness: 2
  mc_steps: 1
  opt_steps: 1
  refine_steps: 1
  num_pose: 2
  tor_lib: false
```

Run each CLI directly with `input.yaml`, a 30-second timeout, no
visible GPU and one thread. Retain the exact inputs, exit, logs and
outputs. Check each result against the matching full-word case using
`cmp` on `poses/ligand_ejm42_enriched_1.sdf` within the same engine.
Keep the paired decisions, including failures.

The focused tests first gave 22 failures and 13 passes. A subsequent
loader regression enumerated all 456 case and field combinations,
accepting 132 and rejecting 324. It did not run the upstream executable
for those permutations. With this additional test all 103 tests below
passed. The corrected host also passed both
unmodified upstream `tests/test_score_only.py` cases. For the local
suites set `ORIGINAL` to the pinned upstream root.

```bash
python3 -B -m pytest -q tests/test_compat_follow.py tests/test_config.py \
  tests/test_real_scalars.py tests/test_community_compat.py tests/test_dms.py \
  tests/test_template.py tests/test_stale_outputs.py
```
