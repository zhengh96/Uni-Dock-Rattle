# Decimal box coordinates and weights in CPU YAML

The same YAML scalar can denote a file, an integer and a real value.
The CPU reader uses the target type. With the input below, the ligand
filename is `010`, the seed is 8 and the box center is 10 Å.

```yaml
Inputs: {ligand_dms_full: &v 010}
Advanced: {seed: *v}
Settings: {center_x: *v, rescore_weights: {gauss1: *v}}
```

This is an excerpt, not a complete docking input. In the upstream tree
at `bd2c5a876ac95e2047f53b2faf5c34325614fa6e`, see
`unidock/unidock_engine/src/config/parse.cpp` lines 61–87 and 161–172
and `include/yaml-cpp/node/convert.h` under the same engine directory.
PyYAML normally resolves plain `010` as an octal integer before the host
can read its original spelling. Converting that 8 to a float silently
moves the box center and also changes an overridden scoring weight.

The [CLI loader](../ud2/cli.py) now processes signed, zero-padded
digit strings tagged as integers in real-valued options as decimal
values. These options cover box coordinates and dimensions, inner box,
RMSD and energy thresholds, the three weight maps, bias strength and
ring parameters. Paths and integer options keep their own interpretation
even when they share the same anchor. The Python API, PyYAML defaults
and numerical program are unchanged. This check does not establish
general compatibility for arbitrary tags, numeric bases or separators.

## Fixed-pose controls

We used the known upstream TYK2 EJM42 fixture on one Linux CPU with
Python 3.12.2. The two series change one key each. Every call exited
zero, and each SDF retained the input coordinates of all 35 atoms to
within 0.0001 Å. For each host the complete SDF for `010` was identical
to exactly one of its two controls, `8` or `10`. The candidate controls
were unchanged byte for byte across the host fix.

| Field given as `010` | Upstream CPU 0.4.8 | Host `7b5ee37` | Host `acaf285` |
|---|---:|---:|---:|
| `Settings.center_x`, matching control (Å) | 10 | 8 | 10 |
| Residue energy entries for that box | 191 | 203 | 191 |
| Pose score for that box (kcal/mol) | 10972397.000 | −2.758 | 10972396.993 |
| `Settings.rescore_weights.gauss1`, matching control | 10 | 8 | 10 |
| Pose score for that weight (kcal/mol) | 812.620 | 650.221 | 812.619 |

The deliberately displaced box gives a large penalty. The deliberately
large positive weight makes rescore changes easy to distinguish. In the
weight series the affinity stayed at −2.764 kcal/mol. Cross-engine scores
are not identical. This tests option interpretation on a fixed structure,
with no claims about realistic weights, docking quality or speed. Verified
Rattle CPU time share was unmeasured.

## Reproduce

Use separate directories for each call. Start with the direct input
case of upstream `tests/test_score_only.py`, including CPU count 1,
seed 9996, decomposition on, torsion library off and no minimization.
Use the [pinned inputs](community-tyk2.md). For the center series,
replace only `center_x: -4.5569` with `8`, `10` and `010` as the
unquoted scalar. For the weight series keep the original center and add
`rescore_weights: {gauss1: 010}` under Settings, substituting the same
three spellings in turn. Keep the YAML text intact. Run `ud2 input.yaml`
in each directory and compare `poses/ligand_ejm42_enriched_1.sdf` with
`cmp` within each series. Check `vina_pose_score`, `vina_affinity_score`
and the number of whitespace-separated fields in `residue_inter_energy`.

The upstream executable had SHA-256
`3df4b6115c30e32d81e22fbe359d52af5cffb65965d6b8034474cc3cd597ed56`.
Both host fixtures used `bin/ud2` and `ud2/*.py` from their respective
commits with a separate copy of the [historical native executable](preview-runtime.md)
in `libexec/dock`, SHA-256
`47cbcc985f2107c3bbf598e0c3922b49cd7591fc941d750bed0ad7b2eb657308`.
These were isolated host tests, with no newly built release.

The [targeted tests](../tests/test_real_scalars.py) first reproduced five
failures among 15 cases. After correction, the original run, which also included the private skill-integrity tests,
passed 85 tests in the following groups. Set `ORIGINAL` to the pinned upstream root for the fixture checks.
The corrected host separately passed both unmodified upstream
`tests/test_score_only.py` cases using its own CLI first on PATH.

```bash
python3 -B -m pytest -q tests/test_real_scalars.py tests/test_community_compat.py \
  tests/test_config.py tests/test_stale_outputs.py tests/test_dms.py \
  tests/test_template.py tests/test_skill_discovery.py
```
