# Angle dispatch in an external Cartesian row

For each reached pair in [the external loop](../physics/src/objective.rs),
the independent condition for calling [angle](../physics/src/score.rs)
has three parts.

1. The search has angles enabled.
2. A donor on one site faces an acceptor on the other, in either order.
3. The returned centre distance is strictly below the returned sum of
   radii in Å.

[CartesianAngleGate.dispatch](../roundoff/src/CartesianAngleGate.antt)
proves equivalence in both directions. The last test compares the
exact rational values of **two represented lengths**. For example, at
3 Å with radii 1.5 and the next binary64 value above 1.5, the real sum
exceeds 3 but the represented sum ties. The gate stays off.

## How the caller supplies the evidence

`external_rows` takes the [typed row](cartesian-typed-external.md) runs
and classification calls plus a gate receipt at each hit. The receipt
binds the Boolean tag of a reply to `N.angle_gate` with the returned
surface slots 0 and 1. It records that the host copied the selected
weight, ligand derivative and attachment state into the model and the
gradient supplement. A missed candidate needs no gate receipt.

`checked_rows` can also start from the first field of
[CartesianOuter.external](../roundoff/src/CartesianOuter.antt) with the
same model, rows, journals and supplement. It obtains finite comparison
inputs from the actual displacement and surface contracts, coordinate
domain and strict cutoff. It obtains the cross-site roles from the
typed classification. The conclusion uses the same search-gradient
return and the derivative and side read by `CartesianJournal.make`.
Using an empty set of rows as a claim about the whole pocket still
requires the outer coverage proof.

If any eligibility check fails, the selected weight is one, all three
ligand derivatives are positive zero and the attachment is absent.
If the gate fires, the selected values are those of the supplied angle
reply. Weight one also occurs for an active donor with no explicit
hydrogens. The theorem leaves donor geometry, the winning role,
attachment choice, native update receipts and live array identity to
the caller. It does not derive the host's control flow from Rust source.

## Distinguishing cases

| Change | Witness |
| --- | --- |
| Admit equality | Both returned lengths are 3 Å |
| Use both marks of the receptor | An acceptor ligand faces a donor-only receptor |
| Default to zero weight | Disable angles on an overlapping hydrogen bond |
| Compare radius with gap | Distance 2 Å, sum 3 Å and gap −1 Å |
| Pass a constant unit weight | D at 0, H at −1 and A at 2 Å have cosine +1 and weight zero |
| Infer no dispatch from weight one | The `unit_active` witness has matching inactive and active operands |

After generating the matching native bindings, run

```sh
(cd roundoff && "$ANTT" report --no-cache src/CartesianAngleGate.antt)
python3 -m pytest -q tests/test_cartesian_angle_gate.py tests/test_cartesian_typed_external.py tests/test_cartesian_outer.py tests/test_proof_sites.py
```

With the bindings from `f76bec6`, the focused uncached report accepted
24 declarations and checked all 308 imported modules using the native
natural-number extension. The 21 focused Python checks passed. All six
[controls](../scripts/proof_audit.py) failed directly at their intended
declarations, first without cache on the matching interface and then
with cached imports on the generated bindings. Verified CPU share for
this change is unmeasured.

## Executable check

Production source `f76bec6` uses the same total Rattle function in
search and rescoring. The official compiler with digest
`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`
replayed the contact, Gaussian, physics and docking actions using existing
standard library artifacts. Contracts, theorems and the final verdict
succeeded. The production ELF has SHA-256
`362a7e857b376a54885f5ad0e38498aae0373e7ac391c355466dbf8fb6019bc9`,
identical to 66f4645. Its numerical outputs for the exposed Astex inputs
1G9V, 1S19 and 2BSM at seed 1234567 matched the archived a9aa303
responses byte for byte. The compiler rejected three independently changed
bodies at `angle_gate.active` after successful contract extraction.
Closing the inequality disagrees at equality. Removing either Boolean
guard disagrees for a strict overlap with only the other switch set.

The [differential checker](../bench/angle_response.py) isolates the
effect of the angle on a donor at the origin, its single bonded hydrogen
and an acceptor at (r,0,0). Both observed energies must be negative.
The cap is then inactive. All other terms cancel when angles are toggled.
With bond coefficient w, radial response R and direction weight ω,
the independent energy difference is ΔE = w R (ω − 1).
The reference uses 90 decimal digits and differences this energy with
a symmetric step of 10⁻³² Å on each of the six movable coordinates.
At exact contact it selects the zero derivative explicitly.

The four hydrogen positions at r = 3.375 Å include opposite orientations
and a rotation of a non-collinear case. Three more comparisons use
r = 3.5 Å and its adjacent binary64 neighbors. The Rattle enumeration
probe at SHA-256
`1072746a97f52f263354d5445447c8542b2f6ca5dc82436c45acf6deb0cb0a8e`
ran 14 RD3 requests. For on minus off, maximum absolute discrepancies
were 2.78 × 10⁻¹⁷ score units for energy, 2.22 × 10⁻¹⁶ score units/Å
for donor derivatives and 6.94 × 10⁻¹⁸ score units/Å for hydrogen
derivatives. Each of the 49 comparisons uses the existing numerical
test tolerance of 5 × 10⁻¹⁴ absolute or relative. These observations
cover only this single-contact family. They do not establish a
floating-point error bound for general angular derivatives.

```sh
python3 -m scripts.gradient_binding --check
python3 -m pytest -q tests/test_angle_response.py tests/test_native_driver.py
python3 -c 'from bench.angle_response import check; import sys; print(check(sys.argv[1]))' "$NATIVE/enum_probe"
```

The release gate writes `angle-response.json`. The direct experiment
used the probe actions from 66f4645 with the newly compiled physics
library. The cold development gate on 2026-12-21 (private development
record, not included in this release) required 98 mutations, including the
five additional wall and anchor checks. Direction selection adds four
controls. Verified instruction share and comparable production performance
remain unmeasured.

The controlled record UDR-20261220-ANGLE01 contains the raw requests,
responses, logs, executable, checker receipts and source archive. Its
manifest SHA-256 is
`634f9db04dfe83710dd08b4d808a69bb4637863c8c5e06ff1e7581aa93e639c5`.
Use the Git archive header for the checker version
`9376408a31c7c84d378e2794e26a8b26629d832c`. The rerun instructions
contain the literal version query.
