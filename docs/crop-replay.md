# UDR-CROP01 · Does one receptor plane explain the TYK2 score discrepancy?

## Exploratory design, revision 1

This fixed-pose diagnostic follows [UDR-R1](research-protocol.md), R1 and R2.
All three box settings and their six printed scores were already exposed in
the compatibility investigation. At the middle setting the original printed
−2.454 and the candidate −2.457 kcal/mol. The candidate host used to reject
the decomposition. The host fix at `5793ac8` retained the numerical program.
The legacy receptor has 2,314 inconsistent hydrogen labels among 4,667 sites.
Keep its explicit Vina types for compatibility. No docking, quality,
throughput, proof or verified CPU share claim follows from this case.

### Fixed evidence and scope

Use only the previously authorized upstream `bd2c5a8` TYK2
`ligand_ejm42_enriched.dms` and `receptor_enriched.dms`, their six existing
SDF outputs and the actual candidate numerical executable from `403b2a6`.
Keep structures, raw responses and paths private. No new reference run,
search, compiler invocation or change to either engine is needed.
The original CPU executable digest begins `3df4b6115c30`.
Pin the input and output bytes and executable by SHA-256. Use the same
single-worker score request with decomposition, seed 9996, two requested
poses, torsion library off and zero minimization steps. The 30 Å cube is
centered at (−4.5569, 25.1376, −13.587). The existing flanking controls
move center z by −0.00001 or +0.00001 Å.

### Intervention and rejection criteria

1. Independently enumerate every receptor index for each box with inclusive
   8 Å padding and explicit nonzero Vina type. Round input, half width,
   endpoint and padding at binary32 and binary64 separately. Require all six
   ordered lists to agree except for atom 387. Both inside lists and the
   candidate middle list must include it. Both outside lists and the
   reference middle list must exclude it. Check the 35-atom pose and ordered
   residue labels across the six archived structures. The reference lists
   are reconstructions from source semantics, not observed instruction traces.
2. Freeze every word of the middle candidate request except receptor 387's
   z coordinate. Score the original, its adjacent binary64 word inward and
   its adjacent word outward, one attempt each, 30 s per attempt. All three
   must encode the same binary32 value. Do not edit the source DMS. Require
   unchanged ligand coordinates and the predicted lists. Keep raw requests,
   stdout, stderr and status, including timeouts and malformed responses.
   Require the original replay to reproduce the archived candidate score
   and decomposition. The inward and outward scores must reproduce the
   respective archived flanks at printed precision, including the reference.
3. Compare the unrounded interaction change (middle minus outward) to
   the sum of all decomposed component changes and to atom 387's contribution.
   Report changes on all other receptor rows, including possible redistribution
   of polar credit. Require agreement between ligand and receptor totals and
   each component within 1e−10 kcal/mol. Require the inward control to
   preserve the interaction and all receptor components within that tolerance.
4. Independently enumerate strict 8 Å contacts of atom 387 from the stored
   coordinates with rational squared distances. Recompute both weighted
   Gaussian terms with at least 60 decimal digits. Require agreement with
   the raw receptor terms to 1e−13 kcal/mol. Treat a residual above 1e−10
   after subtracting Gaussian 2 as evidence against a Gaussian-2-only
   explanation. Report the residual even below that scale. These are
   diagnostic tolerances, not verified error bounds.

A failed check leaves the corresponding explanation unresolved. Even perfect
agreement at SDF precision leaves the reference's sub-display residual unknown.
No reclassification of this single exposed input as a blind sample is possible.

## Result

The single crossing reproduces the discrepancy to the precision of the
original output. The candidate scores a weak attractive contact between
receptor atom 387 (A:SER:23) and ligand atom 20. Indices are zero-based
original DMS IDs. Neither the ligand nor the scoring weights moved.

| Box center z (Å) | Reconstructed original sites | Candidate sites | Original printed interaction | Candidate printed interaction |
| ---: | ---: | ---: | ---: | ---: |
| −13.58701 | 1,647 | 1,647 | −2.457 | −2.457 |
| −13.58700 | 1,646 | 1,647 | −2.454 | −2.457 |
| −13.58699 | 1,646 | 1,646 | −2.454 | −2.454 |

The ordered lists agree after removing 387. All six SDFs agree on 35 atom
positions at printed precision and all 227 ordered residue names. The
middle-plane model rounds the atom to −36.58700180053711 Å in binary32
and the padded lower limit to −36.586997985839844 Å. The atom falls
outside. In binary64 the atom and padded plane compare equal, so the
inclusive test keeps it. This compares two operation sequences on stored
input values. It does not establish which rounded decision is physically
preferable.

The upstream build specified `-DReal=float`. At `bd2c5a8`, see
`src/config/parse.cpp` lines 162–173, `bin/unidock/main.cpp` lines 150–157,
`src/format/dms_reader.cpp` lines 1042–1050 and `src/model/model.h`
lines 304–311 under `unidock/unidock_engine`. The candidate serializes
the binary64 endpoints in `ud2/protocol.py`. See `physics/src/input.rs`
lines 142–152 and `pocket_axis` in `physics/src/lib.rt`.

### One-word control

Unlike the archived flanking boxes above, these three new candidate requests
keep the box fixed. Only the receptor z field in the RD3 section changes.
Any auxiliary force-field data stay fixed. The endpoint is
`vina_pose_inter` from the score decomposition before force-field reporting.

| Receptor 387 z word | Native interaction (kcal/mol) | Nonzero receptor rows |
| --- | ---: | ---: |
| Adjacent inward | −2.4566218137807923 | 195 |
| Original | −2.4566218137807923 | 195 |
| Adjacent outward | −2.453964508783871 | 194 |

The inward perturbation changes the target Gaussian 2 value by about
2.2 × 10⁻¹⁸ kcal/mol. The total rounds identically. The outward perturbation
removes row 387. All other receptor component rows are unchanged and only
ligand row 20 changes. The fixed ligand coordinates agree with all
35 unrounded input positions in every replay.

For that one strict contact, let d be the distance in Å minus the two
tabulated radii. With the pose weights in `physics/src/vina.rs`, the
independent 75-digit computation gives
`−0.041677 exp(−4 d²) ≈ −3.84606517e−21` and
`−0.002722 exp(−(d−3)²/4) ≈ −0.002657304996921211` kcal/mol.
The native receptor Gaussian 2 is −0.0026573049969212115 kcal/mol.
Every other non-Gaussian target term is zero. The response contains a
nonzero first Gaussian even though the second explains the change to the
declared tolerance.

Two residuals measure different summation paths. Subtracting the independent
Gaussian 2 rounded to binary64 from the native interaction difference
(−0.0026573049969211837) gives +2.73 × 10⁻¹⁷ kcal/mol. Using the component
rows instead gives −4.34 × 10⁻¹⁹ kcal/mol (`audit.residual_after_gauss2`).
The latter is the tolerance check reported by `audit.gauss2_only`.
The displayed inter-program difference of −0.003 kcal/mol subtracts
two rounded numbers. The unrounded difference above belongs solely to the
candidate intervention. The original sub-display contribution is unknown.

## Private reproduction

The design was recorded in `720f650` before the one-word controls, after
exposure to the six SDF results. At analysis revision `6efe7e6`, use
the authorized TYK2 directory, the earlier compatibility archive (complete
`baseline`, `green`, and their `-inside` and `-outside` directories), and the
pinned numerical program. Each archive directory contains `score.yaml`,
`sources.sha256`, `exit` and the original `poses` directory. The archived
YAML hashes bind the original bytes, including path strings. Do not edit
them after relocation. The replay uses the explicitly supplied input directory.
Use a private, fresh destination on a CPU-only host. Keep the destination
and the archived inputs outside Git.

```sh
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 15 nice -n 18 python3 -m pytest -p no:cacheprovider -q tests/test_crop_replay.py
taskset -c 15 nice -n 18 python3 -m bench.crop_replay "$TYK2" "$ARCHIVE" "$PROGRAM" "$DEST"
sha256sum "$DEST"/{rosters,summary}.json
```

Execution used Linux x86-64, Python 3.12.2, RDKit 2026.09.3 and PyYAML 6.0.5.
All three processes exited successfully. The private manifest covers the
requests, raw responses, stderr and exit records. The per-attempt timestamps
make a fresh manifest distinct. Compare the deterministic summaries for
this revision in the same environment. No separate cold build was verified.

| Record | SHA-256 |
| --- | --- |
| Design at 720f650 | `9add762bd23b55db2b657f834b57b02f3cfa7c4c27635f26428cda9827b9179f` |
| Private control-a manifest | `d05522ed70f8d2883d6573042c4e083dec1d44fdd2f2410550cec3d3fda61b9a` |
| Six ordered lists | `280ab13ad7b10f08785f46c44d0f3caf29f674a6c67665a6812b9616f2e1e446` |
| Summary with request and response digests | `b0eb2ffa9a2d1680d27365e2271df2d8f9eb85739e33f02b6a6708ef8689f801` |
