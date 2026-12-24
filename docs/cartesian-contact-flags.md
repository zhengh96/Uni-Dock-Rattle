# Contact eligibility in the Cartesian objective

[`Site::contact_flags`](../physics/src/topology.rs) supplies four Boolean
marks per site to one [total Rattle function](../physics/src/lib.rt).
The hydrophobic bit requires two hydrophobic sites. The aromatic bit
requires two aromatic sites. A hydrogen bond is eligible if either
site can donate **to the other site**. One site alone carrying both
roles is insufficient. The kernel tests the left donor first and only
tests the opposite direction if that fails.

## Claim and limits

[`CartesianContactFlags`](../roundoff/src/CartesianContactFlags.antt)
defines donation by two witnesses, one for the donor and one for the
opposite acceptor. Its `Meaning` relates each result slot to the existence
of the relevant witnesses in both directions of implication.
`classification` derives this relation from the three Boolean equations
in `Contract`, using the [physics definitions](../physics/specs/Lib.antt).
`exchange` proves that swapping sites leaves all three bits unchanged.
`dual_once` shows that even if both directions have witnesses, one
Boolean slot is enabled. The first witness alone suffices. These
statements hold for all 256 ordered inputs and involve no rounding.

`receptor_pair` reads the fields of `CartesianRows.prepare` using ligand
and receptor marks at their original indices. `ligand_pair` reads both
indices of a supplied `CartesianTraversal.Prepared` from the ligand.
The latter theorem requires the three equations for that record. It
does not construct the internal pair list. The host must still supply
the correct indices, annotations and returned fields for each reached
call. In particular, these proofs do not validate atom typing, infer
protonation, or certify a choice of donor for angular weighting.

At 381d3f1 the classifier uses `N.contact_flags` in the
[generated contract](../roundoff/src/GradientNative.antt) directly.
[gradient_binding](../scripts/gradient_binding.py) extracts each named
ensures clause. The separate pair-binding audit concerns `pair_base`.
The [typed internal journal](cartesian-typed-internal.md) connects
classification with the full internal return for each reached pair.
It presupposes the correspondence between site fields and live inputs.

In [both Cartesian loops](../physics/src/objective.rs) the cutoff
precedes classification. The bond term in `pair_contacts` also requires
a negative gap. Aromatic scoring is nested inside hydrophobic scoring
and the Cartesian search sets its coefficient to zero. Pair eligibility
alone therefore cannot determine energy, gradients or pair multiplicity.
The exchange result concerns only the three marks. Other inputs, such as
the charge scale associated with the ligand, can depend on site order.

## Independent executable check

[`contact_flags_exhaust_all_site_markings`](../bench/derivatives.rs)
encodes hydrophobic, aromatic, donor and acceptor as 1, 2, 4 and 8.
The oracle uses set intersection on the low bits and a seven-entry
ordered role table on the high bits. It finds 64 hydrophobic, 64
aromatic and 112 bond-eligible inputs, allowing overlap. It checks
both site orders and the slots returned by `Site::interaction`.

For each input, two synthetic fixtures exercise the actual Cartesian
loops in the development build. The first has one ligand–receptor
contact. The second supplies a single internal pair with the receptor
out of range. The tests override carbon site markings, including
combinations absent from the chemistry table. At 2 Å the two 1.9 Å
radii give a gap near −1.8 Å on both flat switches. With angular weighting
disabled and internal scale one, the expected energy is exactly
`−1 × hydro − 2 × bond`. No positive cap applies. Each fixture checks
the single visited key, exact energy and zero gradient.

| Isolated change in the development body | Distinguishing markings |
| --- | --- |
| Accept either hydrophobic site | (0, 1) |
| Copy the hydrophobic answer into the aromatic slot | (1, 1) |
| Allow donor and acceptor on the left site alone | (12, 0) |
| Omit the reverse direction | (8, 4) |
| Require exactly one compatible direction | (12, 12) |
| Exchange aromatic and bond inputs to `pair_interaction` in `search_pair` | (2, 2) in the receptor fixture |
| Exchange aromatic and bond inputs to `pair_contacts` in `internal_gradient` | (2, 2) in the internal fixture |

Each change caused an assertion failure when compiled separately.
To repeat a change, edit only the generated `kernels.rs` after rendering
in a fresh directory, rebuild with `-C opt-level=0` and run only
`--exact contact_flags_exhaust_all_site_markings`. The development
compiler executes the extracted bodies without proving their contracts.

## Proof controls

At `3e2ed54` the uncached checker admitted 83 physics specification
declarations and 1,608 roundoff declarations, including 15 here.
The natural number extension remains trusted. All seven false statements
below received direct `TypeMismatch` diagnostics in the named declarations.
The intact build passed 77 development tests and 82 targeted Python
tests. Only the seven new proof mutations were run in this check.

| False statement | Witness |
| --- | --- |
| `classification` uses the left hydrophobic bit twice | (1, 0) |
| `classification` uses the right hydrophobic bit for aromatic eligibility | (2, 2) |
| `classification` admits only the left donor | (8, 4) |
| `exchange` swaps the aromatic and bond slots | (2, 2) |
| `dual_once` yields two bond slots | (12, 12) |
| `receptor_pair` reads the right mark from the ligand | Key (0, 0), ligand 0 marked 4 and receptor 0 marked 8 |
| `ligand_pair` reads the left index twice | Key (0, 1), ligand 0 marked 4 and ligand 1 marked 8 |

## Native and independent checks

The generated-binding version 381d3f1 passed 112 focused checks, a fresh
AnTT check and all seven direct classification rejections. For the direct
native check we used bootstrap compiler SHA-256
`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`.
Existing action arguments and standard library artifacts were reused.
Interface, bodies, contracts and theorem checks ran anew for contact,
Gaussian, physics and dock, followed by dependency typing or the dock
verdict. The resulting uninstrumented executable SHA-256 was
`3ce4f05a5055177f8682c98e3a1d518d9cbefa733c734b619938485da6242f7b`.
For seed 1234567, Astex 1G9V, 1S19 and 2BSM produced respectively
40,687, 22,306 and 40,273 bytes identical to archived a9aa303 numerical
responses. Standard error was empty. This establishes output agreement
on these requests. It cannot identify an individual inlined instruction,
guarantee the chemistry of either input or establish a speed improvement.

With unchanged production source, six isolated implementation faults
from 2bb4daf passed interface, body and contract extraction, then failed
the designated theorem goal with exit 1. The same diagnostic reader
as the cold build checked the function and clause names.

| Change | Rejected return clause | Witness |
| --- | --- | --- |
| Flip lower-wall sign | wall_axis.derivative | x = −2, faces ±1, slope 10 |
| Drop the subtotal | wall_axis.subtotal | prior 1, x = 2, faces ±1 |
| Scale only the first two axes | box_wall.energy | (0,0,2), faces ±1, slope 10 |
| Repeat left hydrophobic input | contact_flags.hydro | (1,0) |
| Read the right hydrophobic input for aromatic eligibility | contact_flags.aromatic | (2,2) |
| Repeat the forward donor test | contact_flags.bond | (8,4) |

The controlled UDR-20261220-TYPED01-B manifest is
`47c0b92c0744a868b383b8af761b774341b4ace2f758b09c164cef12463a75d6`.
The first capture stopped on a misspelled file path before creating a
payload. The completed archive retains its input list, the corrected
inputs and the list of dependency symlinks excluded from the archive.
No verified CPU share is assigned to this executable. A new cold build
requires all 95 fault checks, including the six above, both narrow-anchor
controls and all three additional wall controls. Historical manifests
retain the checks associated with their recorded revision.

## Reproduction

Use the pinned Linux tools with the toolchain beside the checkout.

```sh
export UNIDOCK_DEV_DIALECT="$(mktemp -d)"
python3 -m scripts.gradient_binding --check
python3 scripts/dev_dialect.py "$UNIDOCK_DEV_DIALECT"
rustc --edition=2024 -C opt-level=3 -C overflow-checks=yes --test bench/derivatives.rs -o "$UNIDOCK_DEV_DIALECT/derivatives"
"$UNIDOCK_DEV_DIALECT/derivatives" --test-threads=1
python3 -m pytest -q tests/test_cartesian_energy.py tests/test_proof_sites.py tests/test_gradient_binding.py
python3 - <<'PY'
from pathlib import Path
from scripts.proof_audit import MUTATIONS, audit, mutation

source = Path("roundoff/src/CartesianContactFlags.antt").read_text()
for name, entry in (("physics", "specs"), ("roundoff", "src")):
    print(name, audit(name, entry)["declarations"])
variants = [row for row in MUTATIONS if row[0] == "roundoff" and row[2] in source]
assert len(variants) == 7
for case in variants:
    print(mutation(*case))
PY
```
