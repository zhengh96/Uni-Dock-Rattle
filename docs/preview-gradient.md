# Check a Cartesian gradient without molecule files

Verified Rattle CPU time share is **unmeasured** for this diagnostic.
None of the 295 observed contacts (private record, not included in this release) enabled
hydrophobic attraction. This synthetic example isolates that term in the
native Cartesian objective, including both of its slope discontinuities.
It uses no upstream engine, DMS inputs or private captures.

## Run from the checkout

Use the native build directory printed by a successful
`python -B -m scripts.native_pair --release build/release`. Keep its
`hashes.json`, `enum_probe` and `enum_probe.verdict` together. The
diagnostic is separate from the staged docking package. Set `NATIVE` to
that build directory and `HASHES_SHA256` to the digest of `hashes.json`
saved at build time or supplied independently by the trusted builder.
Do not execute untrusted binaries. A matching digest alone cannot establish
that the source, compilation or proof checks were correct.

```bash
python3 -B -m examples.gradient.check "$NATIVE" --hashes-sha256 "$HASHES_SHA256"
python3 -B -m pytest -q tests/test_preview_gradient.py
```

The [example](../examples/gradient/check.py) uses Python 3.12 and the
repository's RD3 serializer and [trace reader](../bench/cartesian_enumeration.py).
Only the tests require pytest. The [native probe](../enum_probe/src/main.rt)
parses each request, compares observed and ordinary `Search::cartesian`
outputs bit for bit and compares grid and scan routes. The reader checks
the contact roster, row traces, finite energy and three gradient components.

## Why a centered difference can be misleading

Place a neutral kind-2 ligand carbon at distance r from a neutral receptor
carbon at the origin. Change only the receptor kind from 2 to 3. The
[radii](../physics/src/topology.rs) are identical and the second pair loses
hydrophobic attraction. All 18 evaluations have negative uncapped scores.
With d = r − 2 × 1.9 Å, subtracting off from on therefore isolates
−0.0265 × clamp(1.5 − d, 0, 1) kcal/mol. The reference uses the exact
fractions of the stored binary64 constants. The ligand gradient equals
the radial slope times the outward unit vector.

Sample each radius at offsets −7/1024, 0 and +7/1024 Å. The two knot
fixtures lie on the positive x axis. The smooth control has radius 77/16 Å
and unit vector (2, −3, 6)/7. Each coordinate is exactly representable.
At a knot the two-sided derivative does not exist. The [switch convention](hydrophobic.md)
selects the constant side, while a centered difference averages the two sides.

| Position | Left slope | Right slope | Centered | Projected native gradient |
| --- | ---: | ---: | ---: | ---: |
| d = 0.5 Å | 0 | 0.0265 | 0.01325 | 0 |
| Oblique interior | 0.0265 | 0.0265 | 0.0265 | 0.0265 |
| d = 1.5 Å | 0.0265 | 0 | 0.01325 | 0 |

Entries are rounded to five decimal places in kcal/mol/Å. For these
fixtures the checks require absolute error at most 5 × 10⁻¹⁴ on each
energy and gradient difference in its own units, and 1.5 × 10⁻¹¹ on
each one-sided slope after differencing. These are regression tolerances.
Common errors in the two energies can cancel.

The table comes from two identical reports with the example at `3c77edd`
and a retained Linux x86-64 Rattle probe from `403b2a6`. Both knot checks
rejected substitution of the measured centered slope. Exchanging y and z
also failed on the oblique case. These were output mutations. No new
compiler run, docking quality comparison or speed measurement was made.

| Historical artifact | SHA-256 |
| --- | --- |
| Inventory | `e4982da5ffddb5e3c55cfb878af9f1ebec151b6139459fd4f5da0054f596d059` |
| Probe and verdict | `d1c8cc9f9afe37c6fee75dbe1e4646089ca7186bb8521daab751a393f5f24b9f` |
| JSON stdout | `c00728b5d3de65989f3fac0161ccd458cca365e5cb9fb7247ac1abebba23eab4` |

The same 18 calls ran twice on an isolated copy of the fe1abad cold
build's probe after the 144 build actions. Both reports had SHA-256
`6ab9b5e838884d388c4cbb868b159e95d75221664391c20e10b254ca97ffe114`.
Inventory `f9094ba8f4ce73fce32799c8c19b0c4537d5ea028c68f5165000a1dbf8473eff`
binds the probe and verdict to
`c4538b9cff0084bcdde5fb847ca65675fd1318a7e310478f8d570298b51aa0f0`.
The full negative-control run was pending during this diagnostic.
