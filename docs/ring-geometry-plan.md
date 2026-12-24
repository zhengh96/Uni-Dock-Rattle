# RINGGEOM01 · polygon potential and Cartesian field

Verified Rattle CPU time share is unmeasured. This open synthetic UDR-R1
R2 regression starts at `141340b8`. Existing development examples in
`bench/cartesian_terms.rs` and `bench/derivatives.rs` cover a planar
pentagon, reversal and coincident points. The ordinary enumeration
driver disables alignment and passes an empty ring list. Use a separate
driver calling the unchanged production `Ring::add_gradient` directly.
Run the Rust development export first. Keep any later official build
separate. No molecular corpus, timing or blind outcomes are involved.

## Reference and decisions fixed before execution

Use the uncentered polygon sum A = Σ pᵢ × pᵢ₊₁. Compute alignment as
R = (A·n₀)²/(A·A). Obtain its directional derivative by extracting the
linear term of the uncentered polynomial and differentiating the quotient.
Use exact rationals on stored inputs. Set the normal to +z, amplitude
−3 (strength 2, bias weight 1/2 and ring weight 3) and slope 2. Choose
the midpoint equal to the exact centroid distance, making the logistic
and its derivative 1/2 and −1/2. Use the zero radial convention at zero
distance. Compare the stored area threshold with a strict less-than test.
Equality and the distance cusp test selected outputs only.

Use both polygons below, centroid zero, target (−1,−2,−2), and one
unaddressed site. Scatter the cyclic vertices into original IDs
3,0,4,2,5 and optionally 6. Include original order, reverse, cyclic
shift by one, joint translation by (32,−64,16), and target at the center.

- Five points (2,0,1), (0,2,1), (−2,1,−1), (−1,−1,0), (1,−2,−1).
- Six points (3,0,1), (1,2,−1), (−1,2,1), (−3,0,−1), (−1,−2,0), (1,−2,0).

For a direct cut test take planar vertices (−1/2,0), (0,h), (−1/2,−h),
(1,0), (0,0). Their double area is h. Use the stored 1e−6 and both
adjacent binary64 numbers. Include a coincident pentagon. For sensitivity
also translate the original pentagon and target along x by 2⁵² + 1.
All translated coordinates are exactly representable, yet the sequential
centroid can lose an integer. Record any disagreement with the same
criterion and report separately, even if the implementation is unchanged.

Run every case from both zero and a nonuniform old field. Require finite
output, maximum absolute error at most 2⁻⁴⁰ for energy and every field
component compared with exact rational values. The threshold is a
fixture-specific regression test, with no universal rounding claim.
Keep errors from the large translation in the table and classify this
as a sensitivity challenge separately from the ordinary cases. Require
bitwise preservation of untouched sites and skipped fields. For these
fixtures also require identical energy in both runs and the stored old
field plus the zero-field increment in a single rounded addition. Compare
reversal and translation to their own exact oracle, without demanding
identical floating summation orders.

Reject a wrong program pin, bad exit, diagnostics, missing or extra rows,
nonfinite outputs, unexplained ordinary deviations or write discrepancies.
Keep raw inputs, outputs and failures. Test discrimination against a
reversed cross product, omitted shared term, overwrite of prior gradients
and an inclusive area cutoff. Check regrouping with the old gradient
separately. Do not infer compiler correctness, incidence, end-to-end
search results or a smooth derivative at a switching surface.
