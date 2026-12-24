# RINGTHRESH01 · Does the rounded area gate reach the Cartesian field?

Freeze this exposed synthetic regression before querying the native probes.
A separate calculation on area words suggested that a norm strictly
below the stored gate can round up to equality. Test whether six distinct
vertices realize it with no centroid or area-vector error.

Take T = binary64(1e-6), r its predecessor, h = 2⁻¹¹ and
k in (0, 6, 12, 18, 24, 30, 36). In order use u, v, w, −u, −v, −w with
u = (h,0,0), v = (0,r/(6h),−k·2⁻⁵⁰/(6h)), w = v−u.
The center is zero and the oriented area sum is 6u×v. Independently
check the exact area from stored vertices by rational arithmetic.
Check every host center and area addition against its exact value.
Distinguish the exact gate, the ordered squared norm and the stored
square root. Use a unit z target normal, target (−1,−2,−2), midpoint 3,
effective amplitude −3 and no other contributions. Exact inactive
outputs vanish. An active contribution should be near −1.5.

Run the existing RINGOVERLAP01 direct and RD3 Cartesian diagnostics
on the same seven polygons. Require a negative and an active control,
a strict mismatch at k=18, and agreement between the two probes on
energy and all site words. Check the extra unreferenced site separately.
Retain all inputs, outputs and failures. Changing the host comparison
to skip equality must fail the regression. No engine change, molecular
prevalence, CPU attribution or accuracy claim follows from this test.
