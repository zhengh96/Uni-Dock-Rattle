# UDR-CLIREAL02 · Decimal syntax in CPU YAML

A box center of `0x10` used to reach the host as 16 Å and `1:20` as 80 Å.
The original CPU parser rejects both. The [earlier decimal
fix](real-scalars.md) covered zero-padded integers. The CLI now reads the
scalar before implicit conversion for all the real options listed there.
Use ASCII decimal digits, an optional sign, a decimal point as needed and
an optional decimal exponent. Quoted trailing ASCII whitespace is allowed.
A quoted leading space, a digit separator or an alternative base fails
before dispatch. A shared `010` still denotes 8 for a seed and 10 for a
weight. Python API arguments and the numerical engine are unchanged.

## Independent parser controls

The upstream CPU source is `bd2c5a876ac95e2047f53b2faf5c34325614fa6e`.
Under `unidock/unidock_engine`, see `src/config/parse.cpp` lines 61–80,
103–135, 161–174, 216–261 and 322–339 for the typed reads and their order.
In `include/yaml-cpp/node/convert.h` lines 160–161, the stream reads the
number with leading whitespace skipping disabled, then consumes trailing
whitespace and requires end of input. We used the existing Linux CPU
binary with SHA-256 `3df4b6115c30e32d81e22fbe359d52af5cffb65965d6b8034474cc3cd597ed56`.

For each of the 20 scalar spellings in the first two parameter lists of
[the regression test](../tests/test_compat_config_next.py), replace
`TOKEN` verbatim and run `ud2 config.yml` in a fresh directory.

```yaml
Hardware: {ncpu: 1}
Settings: {center_x: TOKEN, size_z: STOP}
```

All runs intentionally exit 1. Read the failing field in the diagnostic.
Rejection at `center_x` identifies a bad token. Rejection at `size_z`
means the upstream reader accepted the token. This check stops before
input loading. The adapter uses a valid box and a recording dispatcher
to check acceptance separately from output generation.

| Decisions on 20 center spellings | Upstream | Host c7989ec4 | Host 036a02b8 |
|---|---:|---:|---:|
| Accepted | 9 | 18 | 9 |
| Rejected | 11 | 2 | 11 |
| Disagreements with upstream | 0 | 11 | 0 |

The old reader accepted ten extra spellings and rejected `!!bool 3.5`.
The sign loss in `-0` was an additional value discrepancy. To check
values, repeat the nine accepted spellings as `gauss1` below and read
the logged search weight before the deliberate `ff_minimize_steps`
conversion failure. In test order the CPU logged `-0`, `10`, `10`,
`2.5`, `-10`, `10`, `0.5`, `10` and `3.5`. The corrected host matches
each value including the zero sign for both the weight and the center.

```yaml
Hardware: {ncpu: 1}
Inputs: {ligand_dms_full: missing, receptor_dms_full: missing}
Advanced: {ff_minimize_steps: STOP}
Settings: {score_weights: {gauss1: TOKEN}}
```

## Regression and limits

```sh
python3 -B -m pytest -q -p no:cacheprovider tests/test_compat_config_next.py \
  tests/test_compat_preview.py tests/test_cli_integers.py tests/test_config.py \
  tests/test_community_compat.py tests/test_compat_follow.py tests/test_real_scalars.py
```

On Linux with Python 3.12.2 and PyYAML 6.0.5 the 30 new tests gave
21 failures and 9 passes before the change. All 171 targeted checks
passed after the fix. The ring, bias and additional weight regressions
use the upstream source rules. The executable comparisons cover
`center_x` decisions and logged `gauss1` values only. These exposed cases
establish no general agreement for arbitrary tags, range limits,
nonfinite values or rounding at precision boundaries. No docking
quality or speed measurement was made. Verified Rattle CPU time share
is unmeasured and scientific proof coverage is unchanged.
