# RE-003-UDR-01 · Clipping each grid axis independently

Verified Rattle CPU time share was **unmeasured**. This retrospective
development check uses one synthetic case designed after seeing the error.
It detects a wrong argument at the [host call](../physics/src/grid.rs#L45)
even if the contracted window function behaves correctly for that argument.
The original host implementation passed. No engine change was needed.

## Expected row and ordered contact

The [`noncubic_grid_keeps_long_axis_candidates_and_contact` test](../bench/derivatives.rs#L545) parses one RD3 input in Å. The
box from (8,8,8) to (13,24,9) has padded origin zero and upper endpoint
(21,32,17). With 2,000,001 ticks per cell and one million ticks per Å,
the shape is (11,16,9). The query (12.5,23,8) lands in cell (6,11,3),
at linear address 966. All three carbons pass the padded pocket mask.

For each axis the inclusive tick interval of cell k starts at k times
the cell width and ends one tick before the next cell. Take the gap to
that interval, subtract two ticks and clamp below at zero. The table
shows the result **before** capping at 8,000,001. Each receptor cell is
within four cells of the query on every axis. The padded raster accepts a squared sum strictly
below 8,000,001². The contact test uses the original binary64 positions.

| ID | Receptor position (Å) | Lower gaps (ticks) | Raster | Squared distance (Å², rounded) |
| --- | --- | --- | --- | --- |
| 0 | (4.000002,23,8) | (8000002,0,0) | out | 72.249966 |
| 1 | (4.000004,23,8) | (8000000,0,0) | in | 72.249932 |
| 2 | (12.5,22,8) | (0,9,0) | in | 1 |

An independent calculation used exact rational representations of the
stored coordinates. Each scaled value lies within 0.01 tick of an integer.
The ordered candidate IDs are [1,2]. Only (ligand 0, receptor 2) meets
the strict squared cutoff of 64. Replacing `shape[i]` with
`shape[i].min(shape[0])` at the window call gives the y loop an exclusive
upper bound of 11. The query still selects a valid bucket, now empty.

## Isolation and results

Base `b17da911eea7b4903f2bff05a9a907d79f97d597`. The external preview
script and test came from Rattle-Evolve `457efeecab5255b415a85a12e58b6401573edd6d`.
The single mutation affected one line of a private export. Both arms used
Linux x86-64, one CPU, nice 17, Python 3.12.2 and rustc 1.99.0-nightly
`d453bdd8f`. The new test observes actual search visits and the indexed
route in addition to checking both candidate lists.

| Development check | Original | Mutant |
| --- | --- | --- |
| Existing derivatives tests | 76 passed | 76 passed |
| Existing enumeration fixtures | 12 passed | 12 passed, identical output |
| Supplied `evolve_grid_7` alone | 1 passed | Exit 101 at appended line 1449, [] instead of [1,2] |
| Enumeration probe on this RD3 input | Indexed (0,2), equal to scan | Exit 2, indexed result differs from scan |
| With the local regression | 77 passed | Exit 101, 76 passed and only the new test failed at line 483, no visits |

To repeat the local checks, export the base and
`2426850ada5c80d60c891d7afe0af8fb243248d4` each into two fresh directories.
Change only `clipped_window(p[i], shape[i])` in one copy per revision
to `clipped_window(p[i], shape[i].min(shape[0]))`. In each directory run

```sh
export UNIDOCK_DEV_DIALECT="$(mktemp -d)"
python3.12 -B scripts/dev_dialect.py "$UNIDOCK_DEV_DIALECT"
rustc --edition=2024 -C opt-level=3 -C overflow-checks=yes \
  --test bench/derivatives.rs -o "$UNIDOCK_DEV_DIALECT/tests"
"$UNIDOCK_DEV_DIALECT/tests" --test-threads=1
```

For the separate original preview, invoke `bash delivery/RE003/preview.sh "$src"`
from the pinned external export for each base copy. It appends only
`evidence/G04/regression.rs` in a disposable directory. The enumeration
comparison used the same compiler flags and development kernels. Compile
the module declarations of `bench/dev_search.rs` preceding `use std::io`
as the `physics` rlib, preserving relative paths. Link `enum_probe/src/main.rt`
with that rlib after removing the dialect directive, renaming the u8
entry to `probe_status` and calling `std::process::exit(i32::from(probe_status()))`
from a new `fn main()`. Run
`python3.12 -B -m bench.cartesian_enumeration "$probe"` and separately
pass the new test's RD3 string on the probe's standard input.

The private run inventory covers 259 files including the plan, inputs,
mutation, commands, binaries retained by the local harness, logs and exits.
Its SHA-256 is `6dcaa92288c027b9c15de4878029e26159feb0b0d58b61206b431e9adf994f21`.
The compared enumeration outputs both have SHA-256
`8577d4cdbd2f4e05298fdca9b633266d10c699df89c45320fd35e2aa65809a6d`.
The eight timed commands including compilation took 51.699 s in total.
This measures trial cost only. The mutation breaks a host assumption
of the [grid model](cartesian-grid.md). The test exercises that link
for one input. Formal verification, native execution, workload quality
and timing remain separate obligations.
