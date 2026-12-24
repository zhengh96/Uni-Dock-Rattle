# Mathematical scope and machine checks

The standalone audit `evidence/standalone.json` (private record, not included in this release) records the source hashes,
kernel build and declaration counts for Contact, PairGaussian, Physics,
DockAnalysis and DockRoundoff. The counts include definitions and apply
only to the recorded sources. Each transitive module was elaborated and
kernel checked in its no-cache run.
There were no admitted axioms, assumed signatures or holes. The checker trusts the
native implementation of natural-number operations. Its report therefore has
`clean=false`. The audit rejects any additional extension or assumption.

## Contacts

One tick is 10⁻⁶ Å. Shift all coordinates by the same origin before conversion.
For the rational theorem a coordinate has value p/s ticks with positive integer s.
Nearest rounding allows either choice on ties, with ≤ 1/2 tick error per coordinate.
If the true squared distance is strictly below 64 Å², each rounded axis separation
is at most 8,000,000 ticks. A cell width of 8,000,001 ticks therefore suffices to
search the home cell and its 26 neighbours. `rational_grid` proves the statement
in three dimensions by clearing the positive denominator. It assumes that both
points are representable offsets.

`guarded_cells` allows a strictly larger error of less than one tick including
floating preprocessing. Two such tick values can differ by 8,000,001 ticks for
an active pair, still at most one cell apart. This is why removing the one tick
of padding fails a separate mutation check. The theorem uses exact rational
offsets, which include the differences of finite binary64 inputs.

### Finer grid used by the search

The production source uses 2,000,001 ticks per cell and at most four cells in
each direction. `fine_cover` proves that for an exact distance below 8,000,001
ticks and errors below one tick per coordinate, each pair is in the enumerated
range and also passes the raster test. For a receptor axis tick x and query
cell k, its inclusive interval is [2,000,001k, 2,000,001k + 2,000,000]. Subtract
two ticks from the distance to this interval and clamp to [0, 8,000,001].
`axis_lower` bounds this value by the exact unrounded coordinate separation.
`raster_cover` sums the three squared lower bounds after clearing the common
denominator. This removes cells near corners without dropping active pairs.

### Binary64 bounds

The [distance module](../roundoff/src/Distance.antt) imports the very same
`Physics.distance2`, `Physics.scaled` and `Physics.shifted` expressions used
by the [numeric contracts](../physics/src/lib.rt). It uses Rattle's
`Proofs.Tracking.accurate` on the sequence of IEEE operations, including
subnormal results. The input coordinates and stored origins must be finite,
representable in binary64 and at most 16,384 Å in absolute value.

* `distance_error` proves finiteness and an absolute error of at most 1/131072 Å²
  for the three rounded differences, three squares and two additions.
  `cutoff_safe` uses the actual binary64 comparison with 64. A passing result
  implies an exact squared separation strictly below (8.000001 Å)².
* `conversion_error` proves an absolute error of at most 1/65536 ticks for
  (coordinate − origin) × 10⁶ + 0.5. If the integer t satisfies
  t ≤ rounded result ≤ t + 1, `quantization_error` bounds each coordinate
  error by 0.501 ticks. `grid.rs` checks the scaled range before conversion.

These bounds refer to the exact rational values of stored inputs. They exclude
uncertainty in experimental coordinates and prior pose transformations. The
integer-cast premise, common-denominator embedding into `fine_cover`, list
construction and compiled contracts still need end-to-end verification.

The grid pushes each receptor index into the neighbouring query lists in
original order. This preserves repetitions. A query outside the lattice or
an oversized grid uses the same full scan and narrow test. Only membership
in the broad phase uses rounded ticks.

The exact lattice test and physical test can disagree at the cutoff. The physical
distance can change by up to √3 ticks under independent rounding. Use lattice cells
to enumerate candidates, then perform the final test on the original coordinates.
`grid_preserves_contacts` and `grid_preserves_fold` concern an order-preserving filter
on a list of lattice points, including repetitions. A concatenation of cell lists
in spatial order requires a separate ordering argument or summation error analysis.
The repulsion numerator and the two ramp numerators are exact for integral tick
distances. The hydrophobic and hydrogen-bond responses change by at most the
distance error divided by 1 Å and 0.7 Å respectively. No bound on a floating
distance calculation follows from those lemmas alone.

### Floating-point soft cap

[Cap.antt](../roundoff/src/Cap.antt) checks the same `Physics.energy` and
`Physics.partial` expressions used in the executable contract. For positive
binary64 u ≤ 128 kcal/mol and each derivative input g of absolute value at
most 16,384 in its native units, let t = 10/(10 + u) in exact arithmetic.
The checker proves the rounded energy is finite and within 2⁻⁴⁰ of u t.
The radial and angular derivative outputs are finite and each within 2⁻³³
of g t². The positivity premise uses the IEEE comparison. When it returns
false, the inputs pass through unchanged. This last equality alone does
not imply finiteness. The approximation bound includes rounded addition,
division, squaring and final multiplication, including underflow. Input
errors in u and g, summation over contacts and minimizer decisions are
outside this local bound. Large user-defined weights can exceed the domain.

The [binary64 probe](../bench/check_numeric.py) checks raw IEEE bits as well
as absolute errors against Python rational arithmetic. It covers signed zeros,
subnormal numbers, adjacent binary64 values and domain endpoints. Among
4,396 development cases (`evidence/dev-numeric.json`, private record, not included in this release), 1,632 distinguished
the older test model's division by (1 + u/10) from multiplication by the
rounded ratio. The current test model follows the executable's order. Results
recorded through 0d575fb used the older model. The development test exercises
the probe protocol and test model. The Rattle probe must pass separately.
Each row also tests a BFGS entry against the exact expression on its rounded
inputs, the Armijo decision, acceptance and best-state replacement. Inputs
include signed zero and ties. The error bound for an entry is in Minimization.

### Gaussian pair energy and slope

Both the [executable kernel](../gaussian/src/lib.rt) and the standalone
argument and roundoff lemmas use the [same binary64 specification](../gaussian/specs/Lib.antt).
The kernel exposes the actual rounded exponent arguments, exponential
values, components, sum and slope. The probe consumes all eight values.
Search consumes the final four. The standalone theorem takes the eight
source postconditions as premises. Proving that the native function
satisfies them requires a separate Rattle verdict. Measurements in the
docking executable are a further requirement.

For the represented surface separation d and two represented weights a and b,
let p = a exp(−4d²) and q = b exp(−(d−3)²/4) in real arithmetic.
[`returned_error`](../roundoff/src/PairResult.antt) takes any tuple satisfying
the eight clauses and finite binary64 inputs with |d| ≤ 6 Å and |a|, |b| ≤ 1.
It proves that all eight outputs are finite. The absolute error of the returned
energy in slot 6 relative to p + q is at most 2⁻³⁹ kcal/mol. For the radial
slope in slot 7 relative to −8dp − (d−3)q/2 the bound is 2⁻³⁵ kcal/(mol Å).

The proof derives every additional premise of
[`gaussian_error`](../roundoff/src/Exponential.antt) from the tuple contract.

* Slots 0 and 1 equal the two rounded arguments. Finite canonical equality
  preserves the sign of zero. The sign of each multiplication follows the
  IEEE sign rule even at underflow. Both arguments have their sign bit set.
  `signed_zeros` checks d = +0, −0 and 2⁻¹⁰⁷⁴ at the first peak or its vicinity
  and d = 3 at the second.
* Slots 2 and 3 satisfy the two
  [`Near64`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/library/core/specs/Numbers/Elementary.antt#L55-L58)
  clauses imported from the [pinned core source](../roundoff/core-spec/antt-project.json).
  Finiteness of the arguments selects the ordinary real branch.
  Both allowed rounding cases, including double rounding for tiny results,
  imply finite binary64 outputs of magnitude at most 2 here.
* The rounded sum and slope are finite by `mix_error`. A finite sum also
  excludes nonfinite summands. This makes the canonical equalities for both
  weighted components and both final outputs exact, including signed zeros.
  The bounds therefore hold for the returned tuple with its actual exponential values.

The [contract test](../tests/test_pair_result.py) compares the eight source
clauses to the standalone `Contract` in order. The projects import the same
source under separate module names. This text check guards against drift.
The [proof audit](../scripts/proof_audit.py) requires direct rejection after
reversing the product sign, replacing −0 by +0 or swapping the two final slots.

[`argument_error`](../roundoff/src/Gaussians.antt) bounds each exponent argument
error by 2⁻⁴². The exponential is 1-Lipschitz on the nonpositive half-line by
its derivative. The error from the library contract at a rounded argument is at
most 2⁻⁴⁹, yielding a combined bound of 2⁻⁴¹ per exponential. At fixed exponential
outputs, the rounded products and final sum contribute at most 2⁻⁴⁸ for the
energy and 2⁻⁴¹ for the slope. The proof includes the influence of both
exponential errors on the slope. Formation of d from Cartesian coordinates,
other terms, cutoff decisions and summation across pairs are outside this result.

The development probe uses 100-digit decimal exponentials as a numerical
cross-check. It measures each exponential independently to expose compensating
errors. Maximum observed errors in 4,396 rows were 0.503 units in the last place
or less for either exponential, 1.43 × 10⁻¹⁶ kcal/mol for energy and
3.15 × 10⁻¹⁶ kcal/(mol Å) for slope. These observations cannot certify the
library contract on all inputs.

### Gaussian and repulsive pair energy

Let h = min(d, 0) and let w be the represented repulsion weight, |w| ≤ 1.
[`pair_with_repulsion`](../roundoff/src/RepulsionPair.antt) connects the
returned Gaussian tuple to the three output clauses of `add_repulsion`.
It derives |g.6| ≤ 4 and |g.7| ≤ 128 from the Gaussian clauses and bounds
above. The energy differs from p + q + wh² by at most 2⁻³⁹ + 2⁻⁴¹ kcal/mol.
The radial derivative differs from −8dp − (d−3)q/2 + 2wh by at most
2⁻³⁵ + 2⁻³⁹ kcal/(mol Å). The penalty component alone has absolute error
at most 2⁻⁴² kcal/mol. The real penalty is differentiable at d = 0.
The rounded operation preserves the input sign for a zero gap.

Six rejection tests change a penalty operand, halve the slope coefficient,
lose a negative zero, swap energy with slope at each of two interfaces,
and double the weight in the derivative. The implication assumes the
contracts hold. The Rattle implementation proof, build and sampled
execution require separate evidence.

The [contract binding](pair-binding.md) extracts the eleven postconditions
and argument positions from the two-call `pair_base` source. It checks the
generated term against independent energy and derivative statements.
The [separate binding audit](../evidence/pair-binding.json) exercises ten
direct type errors and one self-consistent wrong-weight control. The
proof gate compares its new results with the recorded source digests.

### Hydrophobic, hydrogen-bond and electrostatic switches

For represented endpoints a, b and argument x, the response is one when
x ≤ a, zero when x ≥ b, and (b − x)/(b − a) otherwise. On the open interval
its slope is −1/(b − a). At each breakpoint the one-sided derivatives
differ. The executable selects the flat side. These are switches on the
surface separation for hydrophobic contacts [0.5, 1.5] and hydrogen bonds
[−0.7, 0], and on center distance for electrostatics [6, 8], all in Å.

[`switch_error`](../roundoff/src/Switch.antt) uses comparisons of exact
rational values to specify the branch. It proves exact values and zero
slopes on both closed saturation regions. On the open interval both
results are finite and have absolute errors at most 2⁻⁴² in the dimensionless
value and 2⁻⁴² Å⁻¹ in the slope. All three binary64 inputs have magnitude
at most 8 and b − a ≥ 1/2 in exact arithmetic. The proof tracks the
subtraction errors in both numerator and width and the rounding of both
divisions. In particular b/(b − a) = 1 + a/(b − a) gives the tracking
solver a relation for the shared reciprocal.

This result uses the exact rational representation of the binary64 endpoint
−0.7. It excludes conversion from decimal, formation of the argument and
all downstream weights and products. It applies to the expressions in the
[`descending` contract](../physics/src/lib.rt). The Rust development model
and Rattle implementation require separate executable checks.

The [probe](../bench/check_switch.py) includes both endpoints and their
nearest neighbors. A rounded width of 0.5 can hide a smaller exact width
when a = 2⁻⁶⁰ and b = 0.5. The driver uses the residual to reject this case
and its reflection. This input guard is tested independently of the theorem.
Of 697 rows, 658 exercise the linear branch, 27 the lower saturation and
12 the upper saturation. On Linux and macOS, the largest measured errors
were below 5.56 × 10⁻¹⁷ and 5.90 × 10⁻¹⁷ Å⁻¹. A three-system replay (`evidence/switch-astex.json`, private record, not included in this release)
of the development models retained output bytes with shared macOS CPU
ratios 0.975 to 1.013. No production speed claim follows.

## Accumulating signed contact energies

[`sum_error`](../roundoff/src/Reduction.antt) follows a sequential left fold
of `Physics.accumulate`, in the order of the terms. Let s be the exact
initial reference, with absolute uncertainty e. Each binary64 term represents
a rational target xᵢ within absolute error eᵢ. Require that the initial
accumulator and terms are finite binary64 values and that

\[
  |s| + e + \sum_i (|x_i| + e_i + 2^{-31}) \le 2^{20}.
\]

The result is finite and differs from s + Σ xᵢ by at most
e + Σ(eᵢ + 2⁻³¹). The induction uses the remaining budget to bound each
rounded partial sum. It permits mixed signs and cancellation. It does not
assume that the rounded partial sums already satisfy the conclusion.

For an ordered list of uncapped, represented pair energies uᵢ with
|uᵢ| ≤ 128 kcal/mol, [`capped_sum`](../roundoff/src/ContactSum.antt)
starts from binary64 zero. It applies the positive branch 10uᵢ/(10+uᵢ)
or the identity for nonpositive uᵢ. The target is the exact sum of those
quantities. Taking each eᵢ = 2⁻⁴⁰ in the budget above gives an absolute
error of at most n(2⁻³¹ + 2⁻⁴⁰) kcal/mol. For 8,191 contacts even the
conservative bound of 128 per term fits the budget. Larger lists may fit
depending on the individual magnitudes. The numerical probe limits a single
test row to 8,191 terms. The docking engine has no such length limit.

This bound starts at the represented inputs to the cap. It excludes upstream
errors in forming each raw energy and choosing the contact list.
[`Search::cartesian`](../physics/src/objective.rs) also adds wall, restraint
and torsion terms. Applying the general theorem to a full evaluation requires
error certificates for those terms, the total budget and correspondence
between the observed iteration and mathematical list.

### Order of restraint and contact terms

[`reorder`](../roundoff/src/Permutation.antt) considers any two permutations
of a list of triples (represented term, exact rational reference, absolute
uncertainty), including repeated and negative terms. The permutation
relation preserves multiplicity. Associativity and commutativity of
rational addition give the same exact total in both orders. Each binary64
sum starts at zero. Under the validity and budget above for both inputs,
their absolute difference is at most the sum of the two propagated error
bounds. This follows by applying the ordered-sum result twice and comparing
with the common exact target. No bitwise invariance is required.

Applications include a permutation of an alignment table at a fixed pose.
Every term must still be present, and its own reference error certified.
Ignoring an early run of interleaved constraints breaks the permutation
premise. The proof does not establish that a parser visits every row or
that a changed score leaves the optimizer trajectory unchanged.

The [probe](../bench/check_reduction.py) independently reconstructs every
addition in binary64 and the reference with rational arithmetic. The two
lists (−5, −2⁻⁵⁴, 10) and (−5, 10, −2⁻⁵⁴) have identical exact sums after
capping and different rounded sums. The maximum error over 135 development
rows was 4.493 × 10⁻⁹ kcal/mol or less. The macOS arm64 replay (`evidence/ordered-astex.json`, private record, not included in this release)
compared the development binaries at 6f2cfc8 and 8b28197 with the
same seed 1234567 in both orders on Astex 1G9V, 1S19 and 2BSM. All emitted
bytes agreed per system. Median CPU time ratios ranged from 0.956 to 1.007
in a shared environment. No speed improvement is inferred.

To replay, build each test binary in its own checkout, prepare the three
fast-mode YAML files using `bench.run.config`, then run
`python -m bench.profile_grid BEFORE AFTER output.json FILE1 FILE2 FILE3 --repeats 2`.

## Ordered pose scoring

[PoseScore](../roundoff/src/PoseScore.antt) models a row for each typed
ligand heavy atom. A row contains the ordered signed receptor contact
energies and ends with the polar environment contribution. Both modes of
[the scorer](../physics/src/score.rs) immediately add each completed row
to the intermolecular sum. The detailed pass also stores the row totals.
For the same ordered binary64 terms, the proof equates the streaming sum
with materializing all row totals and then summing them in order.
The final addition order is (intra + inter) + wall.

For the rational target, give each ingredient its own absolute error in
kcal/mol. Require the reduction budget above independently per row, across
the completed rows and for the final additions to intra. Under those
conditions, the final uncertainty is the sum of the input uncertainties
(including intra and wall), plus 2⁻³¹ for each row addition, each outer
addition and each of the last two additions. The proof includes mixed
signs, empty rows, an empty outer sum and cancellation. It assumes the
same list of terms. It does not verify neighbor discovery, polar credit
formation, equality of mutable buffers, force-field terms or affinity
normalization. The 2²⁰ magnitude budget can fail in a real call. A single
heavy atom 2 Å outside the scoring box yields a wall penalty of 2,000,000
kcal/mol. Real contact targets also need separate rational enclosures
before the input error premise holds. See the two-pass replay (private record, not included in this release).

## RMSD clustering before refinement

For a positive finite radius r in Å and a nonempty list of n matched
atom pairs, clustering requires D < T, with D the exact sum of the
squared 3D displacements and T = nr². Values are those stored in binary64.
Each occurrence in a mask contributes one term, including repetitions.
At r = 0 the code returns false. This comparison uses a common receptor
frame, with no symmetry optimization or rigid fit. The separate scientific
evaluation enumerates molecular symmetries when comparing to a crystal.

For an empty heavy-atom list the reference
[cal_rmsd_pair_cpu](https://github.com/dptech-corp/unidock-agent/blob/bd2c5a876ac95e2047f53b2faf5c34325614fa6e/unidock/unidock_engine/src/cpu/cluster_cpu.cpp#L17-L29)
assigns distance zero by convention. The mean of zero observations
is undefined. Use a separate branch for this interface convention.
[empty_radius](../roundoff/src/Guarded.antt) proves that the binary64
comparison of zero against a finite radius r is true exactly for r > 0.
This includes every positive subnormal with zero decision error. The
test exercises the shortlist with two poses, radii 1, 2⁻¹⁰⁷⁴ and 0 Å,
and a nonempty control. The [dispatcher](../physics/src/pipeline.rs)
expands an omitted index list to all sites with nonzero type. The
empty case here means the list is still empty after expansion. Mask
construction and calling the branch still require executable verification.

The three-system replay (`evidence/empty-astex.json`, private record, not included in this release) retained all
output hashes for ordinary masks on Astex 1G9V, 1S19 and 2BSM.
This small arm64 development comparison cannot establish speed parity.

### Exact sum when the rounded comparison is ambiguous

[exact_rmsd](../roundoff/src/Mask.antt) proves both directions of the
strict comparison for finite binary64 inputs and fewer than 2⁶⁴ pairs.
Per atom, calculate (|a − b|² − r²)·2²¹⁴⁸ in 161 signed radix-2²⁶ bins.
The three Cartesian squares cost at most 108 products of magnitude below
2⁵² after accounting for the doubled mixed terms. The radius square
costs nine more. A row therefore has absolute coefficients at most
117·2⁵², less than 2⁵⁹. Combining rows stays within 2¹²³ per bin.
During the final signed carry pass each incoming carry has magnitude
at most 2⁹⁸. Every combined coefficient plus carry fits in an i128.
The sign after the final arithmetic shift resolves cancellation down
to one unit of 2⁻²¹⁴⁸ Å². Equality yields false.

### Fast path and composition

[guarded_rmsd](../roundoff/src/Guarded.antt) uses six stored coordinates
per pair, each of absolute value at most 16,384 Å, r ≤ 8 Å, and an exact
binary64 count n between 1 and 8,192. A running sum s of magnitude at
most 2²⁰ Å² incurs at most 2⁻¹⁶ Å² additional absolute error when adding
one freshly computed squared separation. The computed lower and upper
edges approximate T ± n·2⁻¹⁵ with absolute errors at most 2⁻²⁹ Å².
Each edge therefore protects n·2⁻¹⁶ of accumulated error.

The induction compares s plus the exact unvisited distances with D,
charging 2⁻¹⁶ for each visited term. If s exceeds the upper edge, the
unvisited sum and count are nonnegative, so D exceeds T. Otherwise
the next step starts with a nonnegative s no larger than 2²⁰. At the
end, a sum strictly below the lower edge certifies D < T. All remaining
cases use the exact predicate. No advance bound on D is needed.

The [search comparison](../physics/src/rmsd.rs) routes oversized masks,
larger radii or out-of-domain coordinates to the exact routine. The
theorems cover the modeled arithmetic. Reading the specified atoms,
choosing the domain, casting the count, the compiled array updates and
shifts, and the greedy ordering of the retained poses still require
program-level verification.

The [rational probe](../bench/check_rmsd.py) includes contributions near
the threshold, opposite subnormal shifts, exact ties in several orders,
random systems and an 8,192-pair case. The old rounded sum differs from
the exact decision in 53 of 458 cases. Both the arm64 and Linux x86-64
runs (`evidence/rmsd-numeric-arm.json` and `rmsd-numeric-linux.json`, private records, not included in this release) match all 458.
Additional compiled tests cover the smallest positive subnormal, the
largest finite radius and repeated mask entries. The
Astex replay (`evidence/rmsd-exact-astex.json`, private record, not included in this release) against e0ed0c7 on
arm64 preserved every output byte. Median CPU time over two alternating
orders changed by +0.06%, −1.05% and −3.06% on 1G9V, 1S19 and 2BSM.
These short development measurements cannot resolve a speed difference.

### Earlier rounded comparator and its limits

For matched atoms in the configured order, let xᵢ be the represented squared
separation in Å². With a positive radius r, the earlier comparison used the rounded
threshold fl(fl(r²) n), where n is the number of atoms. A pair is similar
only when the rounded left sum is strictly below the threshold. A radius of
zero disables clustering.

[`prune_correct`](../roundoff/src/Pruning.antt) proves that stopping at the
first failed comparison returns the same Boolean as summing the full list in
the same order. The inputs, running sums and threshold must be good binary64
values. Each term is nonnegative and each exact addition of represented
values has magnitude at most 2¹⁰²⁰. Monotonicity of rounding and preservation
of an already represented value imply monotonicity of each prefix, including
additions too small to change the accumulator. `strict_boundary` excludes
ties. This argument compares two floating-point decisions. A decision
arbitrarily close to the boundary can differ from real arithmetic.

The earlier implementation divided each gap by r before squaring if
squaring a positive r gave zero, a subnormal or an infinity, or the
threshold overflowed. Previously even duplicate poses survived at r = 10⁻²⁰⁰ Å. Numerical
regressions cover that case. The rescaled branch is outside the next theorem.

The [probe](../bench/check_pruning.py) compares the early decision against
full accumulation. The Linux development run (`evidence/dev-numeric.json`, private record, not included in this release)
accepted 582 and rejected 466 of 1,048 cases, including 10 rejected ties.
The macOS arm64 replay (`evidence/pruning-astex.json`, private record, not included in this release) compared the
development binaries before and after the fix on the three Astex inputs
above. Both orders gave identical bytes. Median CPU time ratios ranged
from 0.942 to 1.153 under contention.

### Agreement with the real squared-distance test

Let D be the exact sum of squared Euclidean distances between matched
coordinates as stored, T = nr², and E = n(2⁻¹⁷ + 2⁻³¹) + 2⁻³¹, all in Å².
The theorem [`rmsd_decision`](../roundoff/src/Distance.antt) applies to the
unscaled predicate with the following conditions.

* Each of the six binary64 coordinates of each matched pair has magnitude
  at most 16,384 Å. The represented positive radius is at most 8 Å.
* The represented count must equal the length of the list, at most 8,192.
  The engine uses a nonempty list for meaningful comparisons.
* D + n(2⁻¹⁷ + 2⁻³¹) ≤ 2²⁰ Å². Each separation is nonnegative, so this
  also bounds all prefixes. The hypothesis is on the complete list even
  if the executable stops after a prefix.

When D + E < T the predicate returns true. When T + E ≤ D it cannot return
true. Each rounded squared separation contributes at most 2⁻¹⁷ from
`distance_error`. [`sum_error`](../roundoff/src/Reduction.antt) adds at
most 2⁻³¹ per rounded addition and supplies the range certificates required
for pruning. [`radius_error`](../roundoff/src/Sphere.antt) covers the two
rounded multiplications forming the threshold with a single 2⁻³¹ allowance.
Nonnegativity follows from rounding the squares and both intermediate
additions. No premise assumes a correct result of a threshold comparison.
Converting the index list into the mathematical pairs, the integer-to-float
cast, compilation and subsequent greedy selection remain separate obligations.

For r = 1 Å compare the origin to (1 − 2⁻⁵³, 2⁻²⁶ − 2⁻⁵⁵, 0) Å. The exact
square is below one. Binary64 rounds the sum to one, excluding this pair.
The [rational oracle](../bench/check_rmsd.py) retains this case. In the original 286
checks on each development platform 262 had a strict gap greater than E
and agreed. One of the remaining 24 changed decision. The Astex replay
after sharing the predicate (`evidence/rmsd-astex.json`, private record, not included in this release) preserved every
output byte on the three cases above, with CPU ratios from 0.977 to 0.998.
These measurements use development binaries on a shared host.

## Gradients

The [analytic proof](../analysis/src/Lib.antt) applies to any Archimedean ordered
field and a path inside a smooth branch. It composes the actual derivative rules
for addition, multiplication and reciprocal. Write u = R + H w with radial
terms R and H and angular weight w. For v + u positive the rational branch
u v/(v + u) has derivative

\[
  \left(\frac{v}{v+u}\right)^2
       \left(R' + H'w + Hw'\right).
\]

The [geometry module](../analysis/src/Geometry.antt) derives the derivative of
the dot product, norm, reciprocal length and normalized dot product for two moving
three-dimensional vectors. It uses the Dedekind reals. The caller must establish
nonzero vector lengths, and supply the component velocities. This gives the
derivative of the explicit D-H-A cosine by taking the two paths D-H and A-H.
The radial lemmas handle an affine region, quadratic overlap and weighted
Gaussian w exp(a u²), including the sign of the exponent. They hold for a
differentiable argument on that region.

The [free-donor theorem](../analysis/src/Cone.antt) starts from the polar
coordinates of the optimal-azimuth construction. With donor–acceptor
distance \(r\), polar deviation \(\theta=\phi-\beta\), \(c=\cos\theta\)
and \(s=\sin\theta\), let \(u=rc-1\), \(p=rs\) and \(h=\sqrt{u^2+p^2}\).
For the assumed unit donor–hydrogen bond, the negative cosine of D–H–A
is \(u/h\). Along differentiable paths with \(h>0\), the theorem gives

\[
  \frac{d(u/h)}{dx}
    = \frac{r s^2 r' + r^2(c-r)s\,\theta'}{h^3}.
\]

The proof applies the reciprocal norm rule, \(s^2+c^2=1\) and the chain
rule. The angular ramp divides the result by its positive cosine span on
the live branch. Selection of the azimuth, recovery of the polar derivatives
from moving Cartesian atoms and transitions at the clamp are separate
obligations. Tests independently vary both polar coordinates on 1,253
points, compare explicit hydrogen placements and differentiate each
Cartesian coordinate by finite differences.

`radial_slope` combines both Gaussians, the quadratic overlap, one affine
hydrophobic contribution and a switched Coulomb term on a regular region.
Its arguments s and t are the surface distance and max(1,r)² respectively.
The Gaussian coefficients are −4 and −1/4, with centers zero and three.
Set the overlap weight to zero on the nonoverlapping region. The affine
coefficients select a constant or sloping segment with its weight included.
The electrostatic numerator includes 83 times the weighted product of
charges. `score_slope` adds the angular hydrogen bond to those derivatives,
and `search_slope` proves the derivative after applying the rational cap.
The caller supplies derivatives of s, t and the angle weight. Parameter
selection, eligibility and the real-to-machine rounding of this score
remain separate obligations.

For the search cap apply the path theorem with v = 10 and u positive. The
nonpositive branch is the identity. The exact polynomial remainder for a
positive displacement in the rational branch is checked separately in Contact.
`capped_pair` assumes the constituent derivatives. It does not establish them
at a distance cutoff, an angular tie, a clamp endpoint or collapsed geometry. The cone implementation
uses the reference cosine and derives a consistent sine from it. It sets the
undefined azimuthal derivative to zero on collinearity. It returns no credit at
degenerate bond lengths. These choices require differential tests and a separate
quality assessment.

The [machine arithmetic definitions](../physics/specs/Lib.antt) describe operations
rounded separately to binary64 and compare NaNs up to payload. They do not imply
that an input is finite or certify a real error bound. Standalone checking has
not yet proved the executable satisfies these contracts. Native development tests
exercise the Rust-dialect geometry and radial functions and use a separate
cap oracle. They do not execute the Rattle function `curl`.

## Projection onto rotations

In the [motion proof](../analysis/src/Motion.antt) each entry holds a position
relative to the pivot and a Cartesian gradient. `project` proves by induction
that work along a rotation equals the angular velocity dotted with the sum
of the moments, including the empty and repeated-atom cases. `pullback` shows
that if angular velocity is Jv with J = I + a[w]× + b[w]×² then the gradient
in v coordinates uses Jᵀ, changing the sign on the linear cross term only.
`norm_residual` gives the exact squared-length error of the same operator
as (a² + b²‖w‖² − 2b)‖w×r‖². This is zero for the exact Rodrigues
coefficients. The identities do not bound the computed trigonometric
coefficients or establish that all input mobile sets match the bond graph.

## Nonbonded energy and composition

For squared distance s strictly positive, let u = 1/s and v = u³. The
unclamped pair energy is a v² + b v + q u. The sign of the dispersion
coefficient is already included in b. `nonbonded_slope` differentiates this
expression on a path with known s′. `switched_slope` includes the derivative
of the switching weight. `taper_slope` proves that the polynomial
(1 − t)³ (1 + 3t + 6t²) contributes −30 t² (1 − t)² t′ for t = (r − 10)/2
in the 10–12 Å transition. The derivative of the supplied argument and the
choice of interval are obligations of the caller.

`energy_zero` proves that a constant energy offset preserves the derivative.
Using it for the DMS offset (force field note, private record, not included in this release) requires fixed topology and
parameters. `total_slope` derives the derivative of any finite list sum on
a shared path by induction. Each term must supply a derivative witness at
the evaluation point. Repeated terms contribute repeatedly. The result
does not justify silently removing nonregular terms, reordering a floating
sum, or crossing a clamp.

For a supplied differentiable bond length or angle \(q\), the spring
rule derives \(2k(q-q_0)q'\) from \(k(q-q_0)^2\). For a signed dihedral
\(\phi\) on a smooth branch, the Fourier theorem differentiates every
cosine and sums any finite sequence of frequencies and coefficients.

\[
 \frac{d}{dx}\left[c_0+\sum_j c_j\cos(n_j\phi-\delta)\right]
 = \left[-\sum_j n_j c_j \sin(n_j\phi-\delta)\right]\phi'.
\]

The executable uses six frequencies. Independent tests use a recurrence
for complex multiplication over 1,028 angle and phase combinations, including
the two sides of the principal angle cut. The proof assumes the derivative
of the dihedral and does not certify floating trigonometry or the behavior
of a degenerate plane.

## Minimization

The [inverse BFGS proof](../analysis/src/BFGS.antt) treats a row as an arbitrary
list of tuples (Hᵢⱼ,sⱼ,(Hy)ⱼ,yⱼ). Here s is the realized displacement after
projection, y is the change in gradient and ρ is 1/(sᵀy). The update is

\[
H'_{ij}=H_{ij}+\rho(1+\rho y^T H y)s_i s_j
            -\rho\big(s_i(Hy)_j+s_j(Hy)_i\big).
\]

`fold_row` proves the product with y by induction and `secant` derives H′y=s
when ρ(sᵀy)=1. Equal transposed entries receive symmetric updates in exact
arithmetic. The quadratic form on z is the old one on z−ρ(zᵀs)y plus
ρ(zᵀs)². The theorem requires the old form nonnegative on those directions
and ρ nonnegative. This property does not establish positive definiteness
of a rounded matrix or convergence of a nonconvex search.

The [binary64 analysis](../roundoff/src/Optimization.antt) uses the expressions
in the contracts of `armijo` and `bfgs_entry`.

* For finite Hᵢⱼ, ρ, ρ(1+ρ yᵀHy), (Hy)ᵢ and (Hy)ⱼ of absolute value ≤4,096
  and step components of absolute value ≤16, one update is finite with
  absolute error ≤2⁻¹⁹ relative to the exact expression on those inputs.
  This excludes errors in forming Hy, ρ and the prefactor.
* For finite energy E with |E|≤2²⁰ and directional estimate p with |p|≤2³⁰,
  the line-search threshold differs from E+p/10,000 by at most 2⁻³¹,
  including representation of the decimal constant. Acceptance requires
  the next computed finite energy below E even if the threshold rounds to E.
  `descending` proves nonincrease over any finite trace of these accepted steps.
  This theorem does not cover Metropolis acceptance between local searches.

The caller must use the actual post-projection displacement, handle nonfinite
directions, test curvature and maintain correspondence between its iterates
and the trace. The real secant identity does not hold exactly on rounded
arguments. The proofs do not equate computed decrease with a strict physical
decrease when the energy gap is smaller than the evaluation error.

## Chain minima

The [finite trace proof](../roundoff/src/Chain.antt) uses the same two
Boolean expressions as the contract of `mc_step`. A proposal can replace the
current state when it is no higher in energy or wins the uphill draw. It
replaces the best state only on a strict improvement. The first evaluated
finite energy is the minimized warm start or the first minimized mutation
after randomization. A zero-step request bypasses this loop.

By induction on an arbitrary finite stream of proposals, `minimum` proves
that the best computed energy is an element of the evaluated history, is
no higher than **any** member of that history, and is no higher than the
current energy. `record_move` shows that every strict improvement of the
record is accepted, regardless of the draw. This requires finite binary64
energies. It is independent of the random-number generator, exponential
error and the Metropolis temperature. It says nothing about sampling the
equilibrium distribution, the global optimum, or the quality of the
rescoring order. Pose copying, the generation of proposals and correspondence
between the executable sequence and the formal trace need separate checks.

An executable counterexample concerned the last obligation. For a zero
rotation and translation, adding back the subtracted center changed
−0.41 to −0.4099999999999999 Å. The minimized energy for a zero-step
local run changed from 9.3576921943438 to 9.357692194343802 even though
the caller retained the original coordinates. An identity transform now
preserves the original coordinates bit for bit. The [regression tests](../bench/derivatives.rs)
compare the energy of every retained pose with a recomputation including
the signed torsion range penalty. They check all ten prefixes for four
chains with randomized and warm starts, with and without local iterations.

## Alignment restraints

For a distance r in Å, let t = exp(3(1 − r)) and f = 1/(1 + t).
[`response_deriv`](../analysis/src/Alignment.antt) derives the exact real
rate 3t f². The exponential is nonnegative, so the denominator is at
least one. Completing the square gives 3t f² = 3/4 − 3(1 − 2f)²/4,
with maximum 3/4 at r = 1 Å. `radial_change` applies the derivative
bound over an interval. `table_error` lifts it to any finite sequence
of signed amplitudes Aᵢ with repeated rows, in either direction of
each radius change. If each radius changes by at most ε Å, then

\[
  \left|\sum_i A_i f(r'_i)-\sum_i A_i f(r_i)\right|
  \le \tfrac34\,\varepsilon\sum_i |A_i|.
\]

The [displacement proof](../analysis/src/Displacement.antt) starts with
three componentwise deviations of at most h Å per row. Lagrange's
identity and nonnegativity of the squared cross product give the bound
on the dot product. Expanding the squared displacement then proves the
reverse triangle inequality, including zero-length vectors. Subtracting
the same target from both positions leaves the component differences
unchanged. Thus each radial deviation is at most √(3h²).

For original positions x, output positions y and fixed targets t, suppose
the printed label L differs from the exact score at x by at most p.
`printed_error` proves

\[
  \left|L-\sum_i A_i f(\lVert y_i-t_i\rVert)\right|
  \le p + \tfrac34\sqrt{3h^2}\sum_i |A_i|.
\]

Nearest rounding at four decimals gives h = 0.00005 Å. For example,
at 30 kcal/mol total absolute amplitude, the coordinate allowance is
0.001949 kcal/mol rounded upward. A label rounded to three decimals
adds 0.0005 kcal/mol to **any error already present in the original score**.
The theorem does not prove the formatting assumptions, extraction of
matching rows, binary64 evaluation or executable correctness.
At coincidence the radial response remains Lipschitz, but
the norm has no unique Cartesian gradient. The implementation chooses
the zero vector there. The bound applies to the radial alignment rows,
excluding the separate aromatic ring term.

### From a permuted binary64 fold to an output label

[`label_error`](../roundoff/src/Printed.antt) strengthens the label premise.
For every row let cᵢ be its binary64 contribution, bᵢ a rational reference
and dᵢ a real bound for the discrepancy between bᵢ and the exact response
at the original position. Let eᵢ bound the difference between the exact
value of cᵢ and bᵢ. The signs and repeated rows matter.

The actual stream must be a permutation of the triples (cᵢ, bᵢ, eᵢ).
[`exact_total`](../roundoff/src/Permutation.antt) proves invariance of the
rational target by commuting the addition of adjacent terms. `reorder`
bounds the difference between two admissible rounded sums by the sum of
their absolute error allowances. Each stream must have finite binary64
inputs and satisfy ∑ (|bᵢ| + eᵢ + 2⁻³¹) ≤ 2²⁰. Reordering can change bits.

If p bounds the difference between the printed score and that stream's
zero-initialized, left-to-right rounded sum, the theorem gives

\[
\left|L-\sum_i A_i f(\lVert y_i-t_i\rVert)\right| \le
p + \sum_i(e_i+2^{-31}) + \sum_i d_i
+ \tfrac34\sqrt{3h^2}\sum_i |A_i|.
\]

Here h bounds each coordinate's deviation from the original, with the
target held fixed. The bound includes the rounded additions even at
cancellation, coordinate rounding, row errors and display rounding.
Row enclosures and agreement of the input and executed multisets remain
requirements. A reader that loses interleaved rows violates the latter.
The theorem makes no assumption of a stable pose ranking or optimizer path.

### From stored radius and signed amplitude to a binary64 row

For finite binary64 r in [0,1024] Å and |A| ≤ 4096 kcal/mol, compute
x = fl(3 fl(1 − r)), t = exp(x) and fl(A / fl(1 + t)).
Assume t is a finite binary64 value in [0,32] satisfying the Rattle
Near64 contract for exp at x. Zero after underflow is allowed when the
contract permits it. The reference row uses the exact values of r and A.

1. [Arithmetic tracking](../roundoff/src/Alignment.antt) bounds the
   argument error by 2⁻³⁹ and the rounded quotient error at fixed t by
   2⁻³⁴ kcal/mol. The latter includes the denominator addition.
2. [PositiveExp](../roundoff/src/PositiveExp.antt) proves exp(x) ≤ 30
   for x ≤ 3.01 by bounding exp(301/400) and squaring twice. This
   also bounds the derivative between the exact and computed arguments.
   The error from Near64 at x is at most 2⁻⁴⁴. Including the argument
   perturbation gives |t − exp(3(1 − r))| ≤ 2⁻³⁴.
3. [row_error](../roundoff/src/Restraint.antt) uses the identity
   1/(1+x) − 1/(1+y) = (y−x)/((1+x)(1+y)). Both reciprocals are
   between zero and one. The signed row error is at most 2⁻²¹ kcal/mol.

This leaves radius and amplitude formation, association with input rows,
the exponential library contract and gradients as separate obligations.
The proof makes no claim about the aromatic term or the search trajectory.

The Linux and arm64 development probes (`evidence/alignment-numeric.json`
and `alignment-numeric-arm.json`, private records, not included in this release)
checked 1,128 cases with rational arithmetic and 90-digit Decimal exp.
Both found a maximum row error below 5.62 × 10⁻¹³ kcal/mol. In the
fixed BACE replay (`evidence/bace-alignment.json`, private record, not included in this release) all 120 five-row
permutations matched the independent calculation within the coordinate
and output rounding allowances. The input, per-order output digests
and all trial records match the earlier controlled BACE replay recorded by
2026-12-19 (private development record, not included in this release).
Repeat that experiment with the package built from this branch. It checks
a single fixture and cannot establish a worst-case error.

### Square root of a stored squared distance

Let x be a finite binary64 squared distance with 0 ≤ x ≤ 1023² Å².
The [rational enclosure](../roundoff/src/Root.antt) uses the actual
binary64 square-root definition. Its rational approximation r satisfies
r² ≤ x ≤ (r + 2⁻²²⁷¹)². The rounded result is finite, nonnegative, at
most 1024 Å and within 2⁻⁴² Å of r. [sqrt_error](../roundoff/src/Radius.antt)
compares squares in the ordered real field and gives
|fl(√x) − √x| ≤ 2⁻⁴¹ Å. There is no positive lower cutoff on x.
This statement does not yet include error in forming x.

The [probe](../bench/check_radius.py) squares exact rational midpoints
between the returned float and its two neighbours. Endpoint equality
requires an even significand. It checks signed zero separately. On
arm64 the 3,387 development cases (`evidence/radius-numeric.json`, private record, not included in this release)
included the least positive subnormal, binade boundaries and 1023².
The largest upper half-gap observed was 5.69 × 10⁻¹⁴ Å or less.
The Astex replay (`evidence/radius-astex.json`, private record, not included in this release) compared the numerical
processes before and after the refactor using seed 1234567 on 1G9V,
1S19 and 2BSM. All output bytes matched in both orders. These default
search cases do not exercise alignment constraints. They check for
incidental changes outside the modified path.

### Radius from six binary64 Cartesian coordinates

Take each stored coordinate as its exact dyadic value, with magnitude
at most 16,384 Å. Write q for the exact sum of three squared differences
and s for the computed squared distance, in Å². The [axis analysis](../roundoff/src/Envelope.antt)
and [ordered sum](../roundoff/src/Spatial.antt) prove

    q ≥ 0, s ≥ 0, |s − q| ≤ 2⁻⁴⁹ q + 2⁻⁹⁵.

[distance_envelope and cartesian_radius](../roundoff/src/Distance.antt)
connect the bound to the binary64 subtraction, squaring, two additions
and square root in Physics. For q ≤ 1022² the final radius differs
from √q by at most 2⁻³⁸ Å. [The proof](../roundoff/src/Norm.antt)
compares squares in both directions, including coincident coordinates
without a division by the separation. The additive error covers underflow.
Coordinate preparation, input rounding and decisions at a strict threshold
need separate bounds.

The [development probe](../bench/check_norm.py) reconstructs the exact
dyadic distance, verifies operation order and checks rational inequalities
on squared endpoints. The arm64 run (`evidence/norm-numeric.json`, private record, not included in this release)
covered 1,332 squared distances and 1,070 radii in range. The independent
arm64 and Linux x86-64 AnTT audits agreed on all module source hashes
and all direct mutation rejections. Compilation of the verified executable
is a separate gate.

### Signed tables evaluated at stored and printed Cartesian positions

[evaluated](../roundoff/src/Anchor.antt) composes the radius theorem,
the signed division error and the 3/4 response slope bound. For each
row the computed energy differs from A / (1 + exp(3(1 − r))) by at
most 2⁻²⁰ kcal/mol. Here r is the exact separation of stored positions
and A is the stored signed amplitude, with |A| ≤ 4096. The Cartesian
conditions above apply. The supplied exponential result must be in
[0,32] and satisfy the near-rounding predicate at the computed argument.

[certify and table_error](../roundoff/src/Table.antt) give a bound for
any finite list, including duplicates and cancellation, and any supplied
permutation of its actual row terms. The sum of absolute computed terms
plus n × 2⁻³¹ must be at most 2²⁰. If the label is within p of the
binary64 accumulation and the printed ligand position differs by at
most h per axis, the label differs from the exact radial table evaluated
at the printed positions by at most

    p + n (2⁻²⁰ + 2⁻³¹) + (3/4) √(3h²) Σ |A|.

This theorem requires the same stored targets and amplitudes and a
permutation witness. It excludes aromatic terms, gradients and errors
in constructing or parsing the rows. The recorded arm64 experiment
used a standalone kernel run without a cache.

Both [the alignment objective](../physics/src/objective.rs) and the
[numerical probe](../numeric/src/driver.rs) call the contracted
[`alignment_at`](../physics/src/lib.rt) function. The objective computes
the amplitude before this call. The table checker uses stored amplitudes
and limits each probe request to 255 rows. It tests the exact dyadic
condition q ≤ 1022² before claiming the bound. The probe may evaluate
larger separations, for which this theorem gives no guarantee.

For each table, the checker also replays the individual `norm` and
`align` requests on the same executable, verifies the exact rational
reduction budget, and requires bitwise agreement with the ordered sum
of the returned energies. This detects small changes to the sum inside
the aggregate error tolerance. These numerical checks do not certify
the native compiler or establish the near-rounding premise for all inputs.

The [100-digit comparison](../bench/check_table.py) spans 19 synthetic
tables on arm64 and x86-64 (`evidence/table-numeric-arm.json` and
`table-linux.json`, private records, not included in this release). The maximum raw difference was
1.15 × 10⁻¹¹ kcal/mol or less. Printing energy to three decimals and
coordinates to four gave differences up to 0.100224 kcal/mol for these
stress cases. The BACE fixed-geometry replay (`evidence/bace-table.json`, private record, not included in this release)
preserved all 120 ordered trial records. This dataset has a single geometry.

The [mixed probe](../bench/check_joint.py) applies the strict contact
test and the signed table to identical coordinates. Two cases fall
inside 8 Å and four lie on or outside the sphere. All six retain the
restraint, including the case at 10 Å. The historical development
run (`evidence/joint-numeric.json`, private record, not included in this release) records these counts. This check
does not prove the full composite gradient or native execution.

### Vina surface separation

[cartesian_gap](../roundoff/src/Lib.antt) covers the rounded square root,
addition of stored radii and final subtraction in the Vina interaction.
For finite stored atomic radii a,b in [17/16, 5/2] Å, the Cartesian
conditions above and s ≤ 65 Å², [surface_error](../roundoff/src/Surface.antt)
gives |g| ≤ 6 Å and |g − (√q − (a+b))| ≤ 2⁻³⁷ Å. The upper bound
on |g| is needed for the Gaussian exponent proof. The lower endpoint
of the radius interval leaves a margin even at s = 65.

The original probe, `bench/check_surface.py` at private commit `559a185`, checks the square-root midpoint,
operation order and squared error endpoints using rational arithmetic.
The development run (`evidence/surface-numeric.json`, private record, not included in this release) admitted 1,628
of 2,378 cases using s < 64. The three Astex cases (`evidence/surface-astex.json`, private record, not included in this release)
preserved all output bytes. The standalone proof audit ran on arm64.

Two deliberately retained cases invalidate equivalence of s < 64
and q < 64. Subtracting 2⁻⁵³ from 8 rounds back to 8, excluding an
interior point. Conversely take (4, fl(√48), 0) and (−z, −z, 0)
with z the binary64 predecessor of 2⁻⁵¹. The rounded test admits
an exterior point. These examples concern the decision, even though
the surface error bound holds.

### Strict Cartesian contact

For a computed squared distance s and exact squared distance q of the
six stored binary64 coordinates, [separate](../roundoff/src/Band.antt)
proves that s below 64 − 2⁻⁴⁰ implies q < 64 and s at or above
64 + 2⁻⁴⁰ implies q ≥ 64. All q < 64 imply s ≤ 65, the upper
limit for the surface theorem. [contact_gap](../roundoff/src/Lib.antt)
composes both results under the same coordinate and radius hypotheses.

Inside that band, [the narrow phase](../physics/src/cutoff.rs) treats
coordinates as signed integers in units of 2⁻¹⁰⁷⁴ Å. The squared
threshold in these units is 2²¹⁵⁴. Subtract this threshold and add
the three squared differences as digit products in radix 2²⁶.
Take the sign by propagating the arithmetic carry through all bins.
This path includes equality at both filter endpoints.

[carry_sign](../roundoff/src/Carry.antt) proves sign equivalence for
any finite signed list, using floor division so that a remainder of
one negative unit still has a negative carry. With initial carry zero
and each bin's magnitude ≤ 2⁵⁹, every pre-shift addition fits i64
and the next carry has magnitude ≤ 2³⁴. [put_value](../roundoff/src/Bins.antt)
proves the contribution of an update at an arbitrary index, allowing
implicit zero bins.

The public sign routine also accepts arrays outside the physical
coefficient bound. It widens before addition to i128. For any i64
entry, starting with |carry| ≤ 2³⁸, the pre-shift magnitude is at most
2⁶³ + 2³⁸ < 2⁶⁴. Flooring the quotient by 2²⁶ restores |carry| ≤ 2³⁸.
The [wide_step and wide_pass proofs](../roundoff/src/Buffer.antt)
establish these 65-bit signed intermediate bounds for lists of arbitrary
length with coefficient magnitudes up to 2⁶³. The sign equivalence follows
from [carry_sign](../roundoff/src/Carry.antt). The correspondence of
widening and the signed right shift to these integer operations remains
outside the mathematical proof.

### Signed digit expansion

For a list of signed digits write D(x) = Σ dᵢ Bⁱ with B = 2²⁶.
[outer_value](../roundoff/src/Expansion.antt) proves that adding all
signed products of two sparse lists with integer factor f changes
the total by f D(x) D(y), including repeated indices. Applying factors
1, 1 and 2 to the two squares and cross product yields the square of
the sum. The second input carries a negative sign. The initial bin
at index 82 contains −2²², representing exactly −2²¹⁵⁴.

When each digit pair encodes 2¹⁰⁷⁴ times its coordinate difference,
the final value is 2²¹⁴⁸ (q − 64). [contact_decision](../roundoff/src/Lib.antt)
proves the equivalence between a negative carry and q < 64, alongside
the filter implications. The arm64 standalone audit includes this result.
The model computes the square and cross products in groups.

### Deriving signed digits from binary64 words

For a finite binary64 word, let t be its fraction and e its exponent
field. The magnitude in units of 2⁻¹⁰⁷⁴ Å is m × 2ᵏ. For e = 0
use m = t and k = 0. Otherwise use m = 2⁵² + t and k = e − 1.
[field_value](../roundoff/src/Encoding.antt) derives this identity using
Rattle's IEEE word operations and sign. Both signs of zero and every
subnormal are included. Infinity and NaN are excluded.

[three_chunks](../roundoff/src/Chunks.antt) splits m shifted left by
k mod 26 into exactly three terms. Their starting radix index is
floor(k/26), and the last index is at most 80. The proof uses natural
division and remainder. [axis_encoded](../roundoff/src/Encoding.antt)
then supplies the required signed encoding for a coordinate difference.
[binary64_contact](../roundoff/src/Lib.antt) states the filter bounds
and strict fallback equivalence from the six stored coordinates alone.

### Bounds for the integer arithmetic

[encoding_bound](../roundoff/src/Limits.antt) derives three signed digits
per coordinate. Each has magnitude below B and position at most 80.
The sum of two positions is below 161. Each product has magnitude
below B² = 2⁵² and doubling it stays below 2⁵³. Induction over updates,
rows and outer products bounds accumulation even if every contribution
hits the same bin. Per axis the two squares cost 9 B² each and the
cross term 18 B². Including the negative threshold, the absolute
bound is 2²² + 108 B² < 2⁵⁹. The proof of `carry_safe` therefore
applies the signed carry theorem with zero initial carry.

### Fixed signed array

The [fixed model](../roundoff/src/Buffer.antt) starts with 161 zero
coefficients and puts the negative threshold at index 82. Every valid
update preserves this length. Extra high zeros leave the represented
integer and therefore its sign unchanged. The accumulation proof starts
again from the fixed array to check carry bounds with padding.
[array_contact](../roundoff/src/Lib.antt) proves the final length, safe
carry and exact decision in both directions for the Cartesian domain.
The loop in [cutoff.rs](../physics/src/cutoff.rs) uses the same grouped
products. Indexing, loop refinement and the verified program remain
separate obligations.

### Unsigned shifts and masks

[extract_exact](../roundoff/src/Words.antt) equates extraction from a
64-bit word with the mathematical encoding. The exponent mask has
11 bits, the fraction mask has 52, and the sign test uses bit 63.
For the offset h in [0,25], shifting the masked 26-bit chunk left
by h gives less than 2⁵¹, so taking the low 64 bits drops nothing.
The right shift counts 26 − h and 52 − h are both below 64.
[word_contact](../roundoff/src/Lib.antt) substitutes all six extractions
in the fixed-array theorem. It assumes six valid finite binary64
coordinates with absolute values at most 16,384 Å. The filter requires
the squared distance of the same points, with each difference, square
and left-associated sum rounded as in [distance2](../physics/specs/Lib.antt).
Both [scoring](../physics/src/score.rs) and the
[search objective](../physics/src/objective.rs) obtain that argument
from [separation](../physics/src/geometry.rs) at each call. The public
`inside` function does not check that identity or the coordinate bound.
The proof models unsigned shifts by multiplication modulo 2⁶⁴ or natural
division and masks by AnTT bitwise AND. Connecting these operations to
the executable and its signed carry instructions still requires program
verification.

The [signed digit regression](../physics/src/cutoff.rs) places each
known input bit independently at its absolute binary position before
squaring. For each of the 2,047 finite exponent fields it checks 52
single-bit fractions, zero and all ones, both sign bits and both
coordinate factors. Reversing the sign test in `digits` leaves every
squared coefficient unchanged. The regression detects the reversal
on word `0x0000000000000001` with factor −1, where the low digit must
be −1. These 442,152 checks sample the represented fractions.

The [independent probe](../bench/check_bins.py) converts each coordinate
with `as_integer_ratio` and checks the represented polynomial and sign.
It also splits the exact scaled integers by repeated division, subtracts
corresponding digits before squaring, and compares each of the 161 signed
coefficients. This catches compensating changes in adjacent bins that
preserve the represented integer.

The archived runs checked the polynomial, sign, width and magnitude.
The archived arm64 and Linux x86-64 runs (`evidence/bins-arm.json` and `bins-linux.json`, private records, not included in this release)
both passed 6,146 cases spanning all 2,047 finite exponent fields. The
largest observed absolute bin was 107,875,283,216,891,904. The integer-only
probe includes extreme inputs outside the floating-point filter theorem.
The Astex replay (`evidence/grouped-bins-astex.json`, private record, not included in this release) against the original
exact fallback preserved all output bytes. CPU medians increased by
0.02%, 1.24% and 0.90% on 1G9V, 1S19 and 2BSM over two alternating orders.
These small differences on a shared arm64 host do not establish a speed change.

### Cavity placement

The eight-centre placement rule (sampling note, private record, not included in this release) is a development heuristic.
The [pinned upstream CPU randomizer](https://github.com/dptech-corp/unidock-agent/blob/bd2c5a876ac95e2047f53b2faf5c34325614fa6e/unidock/unidock_engine/src/cpu/mc_cpu.cpp#L74-L87)
draws one centre in the permitted box. Here, odd-numbered chains in
unrestricted randomized searches with positive Monte Carlo length and
no bias compare eight centres, retaining the first on ties. Correctly
evaluating this heuristic does not establish a better binding model.

For one receptor atom with exact squared distance q to the probe centre,
the placement score is 1[q < 64] − 12·1[q < 49/4]. The three possible
values are −11, 1 and 0. Equality at either radius excludes that sphere.
[The shell function](../physics/src/cutoff.rs) computes one squared
distance from the two supplied points and uses it for both filters.
This prevents an unrelated distance from bypassing the exact tests.

The former rounded tests fail even for a single receptor atom at
(2⁻¹⁰⁷⁴, 0, 0) Å. For probes at (3.5, 0, 0) and (8, 0, 0) the old scores
were 1 and 0. The exact separations are strictly inside the respective
radii and give −11 and 1. The [regression](../bench/derivatives.rs)
also reverses the perturbation and tests both ties.

For finite binary64 coordinates of magnitude at most 16,384 Å,
[cavity_contact](../roundoff/src/Lib.antt) proves both strict comparisons
for the same q. The [inner test](../roundoff/src/Cavity.antt) uses
49/4 ± 2⁻⁴⁰ Å² and resolves uncertainty by subtracting 49·2¹⁴ in bin 82.
The identity 26·82 + 14 = 2146 gives the exact scale for 49/4. The proof
covers the 161-bin length and signed carry bounds. It does not establish
the compiled loop, the full atom enumeration or the statistical effect
of selecting one centre among eight probes. The numerical probe enforces
the coordinate bound. The search loop does not enforce it.

On arm64 and Linux x86-64 (`evidence/cavity-numeric-arm.json` and
`cavity-numeric-linux.json`, private records, not included in this release), all 13,860
[directed cases](../bench/check_cavity.py) matched the rational oracle
in the archived development builds.
The old comparisons disagreed in 6,419 cases. This is an adversarial
sample, unsuitable for estimating error prevalence. The
Astex development replay (`evidence/cavity-shells-astex.json`, private record, not included in this release) against
15b1d33 preserved the SDF bytes in both execution orders. Median child CPU
time changed by −0.89%, +0.73% and −0.52% on 1G9V, 1S19 and 2BSM.
Two pairs per system on a shared arm64 machine give limited timing evidence.

### Selecting the exact predicate

[filter_sound](../roundoff/src/Band.antt) proves the values of both
binary64 thresholds and transports strict comparisons to rational
inequalities. The filter accepts below the lower edge and rejects
above the upper edge. The remaining branch uses the signed fallback,
including at both equalities. [filtered_contact](../roundoff/src/Lib.antt)
combines the three cases and proves equivalence to q < 64 in both
directions on the Cartesian domain. The proof presupposes a finite
computed square. A separate guard prevents an unordered comparison
on NaN from falling through to the integer predicate.

The development check (`evidence/filter-numeric.json`, private record, not included in this release) evaluated 776
filter probes, including 193 that required the fallback, and agreed
with the rational oracle for all 14,666 Cartesian examples below.
The arithmetic models in the development probes do not check compilation
of the contracts in [contact_edges](../physics/src/lib.rt).

The [expanded probe](../bench/check_surface.py) includes both endpoint
orders, all axes and every power of two from 2⁻⁵² through 2⁻¹⁰⁷⁴.
Among 14,666 targeted cases (`evidence/cutoff-numeric.json`, private record, not included in this release) the
rounded decision disagreed with the rational oracle 6,152 times.
The corrected branch agreed on all cases. This sample cannot estimate
the frequency of ambiguous pairs during docking. The [compiled tests](../bench/derivatives.rs)
also exercise both search and rescore for intra- and intermolecular pairs.

The arm64 development replay (`evidence/exact-cutoff-astex.json`, private record, not included in this release)
preserved all bytes on 1G9V, 1S19 and 2BSM. Numeric CPU medians
increased by 5.6%, 5.3% and 10.1% relative to the rounded branch
in two alternating orders on the shared host. Keep the observed
regression visible. This is not a performance comparison to upstream.

## Historical poses

The prefix-retention study (private record, not included in this release) evaluated a historical
search variant. The production search retains one minimum per chain.

[Retention](../roundoff/src/Retention.antt) splits a valid proposal trace at
an arbitrary index. The state consists of the current energy and the best
energy seen. At a split, continuing from both fields gives exactly the same
pair as replaying the concatenated trace. Both running minima are attained,
so the final minimum cannot exceed the stored prefix minimum. This reasoning
holds for finite input energies and a fixed sequence of trial energies and
acceptance bits. It is independent of the distribution of those bits.

For a nonempty paired mask within the guarded RMSD domain above, the
prefix passes the energy filter and survives one comparison with the
winner exactly when the final minimum is strictly lower and D ≥ nr².
The strict tests operate on stored binary64 energies and coordinates.
The modeled branches have zero decision error relative to these values.
The result says nothing about energy model accuracy, generation of the
proposal trace, correspondence of energies and coordinates, the chosen
split index, pruning against other representatives or the final rank.
The Rust control flow and binary remain outside this proof.

## Greedy selection before refinement

[Greedy.selection](../roundoff/src/Greedy.antt) models a single pass
over a supplied sequence of pose identifiers. In the production
[shortlist](../physics/src/search.rs), each chain contributes one winner.
The list is sorted by energy using `total_cmp`, with chain index as the
tie breaker. The theorem starts with that ordered input and an empty
list of representatives. It requires a pairing function from any two
identifiers to their matched coordinates. It does not require the
historical prefix-retention variant.

Use a finite nonnegative radius r ≤ 8 Å. Each pairing must satisfy
`Fit`. For a nonempty mask, take n to be the common exactly represented
count in [1,8192] and keep all coordinates within ±16,384 Å. The empty
mask uses the zero-distance convention. Outside this domain the exact
fallback has a separate theorem. Correct routing and pairing of the
coordinates remain assumptions.

The model constructs a Boolean decision for each input occurrence.
The strict test on stored coordinates uses the guarded comparison and
the exact carry sign in ambiguous cases. Representatives in the proof
are stored newest first. The executable checks them oldest first.
Existence of a matching representative is independent of this order.
The proof does not establish identical comparison traces or storage
order. It requires neither symmetry nor transitivity of proximity.

The theorem proves five properties together.

1. Removing the flags from the decision log recovers the input sequence.
2. Every output identifier came from the input.
3. The decisions satisfy the exact rational rule at every step.
4. No kept pose has an earlier kept neighbor.
5. Every input identifier is kept or covered by a kept representative.

These guarantees end before local refinement, inner-box filtering,
pool truncation and energy-window pruning. Priority sorting, later
rescoring, the contents of Rust vectors and the final binary remain
outside the proof.

## Stability of the ranked output

[Greedy.stable_output](../roundoff/src/Greedy.antt) applies to a
nonempty, already ranked list and any fixed decidable directed relation.
Scan from an empty representative list and emit up to a positive limit
in rank order. The output starts with the original first identifier.
Running the same filter again on that output, starting empty, retains
every identifier in order. This follows by reconstructing the trace
from its valid decisions, removing the rejected entries and restricting
the remaining trace to a prefix. It applies to the exact threshold above
when its domain assumptions hold. Truncation does not preserve coverage
of the entire original input. Changing coordinates, the mask or the
relation between scans also falls outside this theorem.

The post-refinement experiment (private record, not included in this release) tests the numerical
implementation before external relaxation. It does not prove equality
between full precision decisions and decisions on serialized SDFs.

## Rejection tests

For each [mutation](../scripts/proof_audit.py), the audit copies the
affected module into an isolated directory and changes one
expression. It requires a direct refusal of the named theorem. Narrowing the cells
to 7,999,999 ticks fails at x = 15,999,998 and y = 7,999,998. Making the cutoff
inclusive fails at the exact endpoint. The finer grid checks also reject
skipping the fourth cell and reducing the two-tick allowance to one.
The six stability checks force a false flag, discard initial state, emit
a rejected item, duplicate a prefix item, invalidate first-place identity
or prepopulate the second scan with the first identifier.
The five nested-sum checks remove a row uncertainty, carry the outer sum
into a row, replace the streamed sum with zero, substitute intra for the
wall, or omit the final propagation of uncertainty.
Replacing the quadratic remainder with a
linear one, dropping the angular derivative, halving the Gaussian slope or
reversing the normalization term of the cosine also leads to rejection.
Alignment mutations drop the factor three, demand a slope bound of
one half or omit a row from the perturbed sum. The Cartesian cases change
the sign of the squared cross product, allow only two components of
roundoff, or omit the label tolerance. For instance, simultaneous changes
of h > 0 on all three axes from the target move the radius by √3 h.
An empty table with L = p > 0 requires the full printing allowance.
Three derivative mutations drop the switching contribution, omit the first
summand's derivative and add a constant energy shift to the slope.
Further mutations omit the derivative of the Coulomb numerator or hydrogen
bond angle, reverse the moment and replace the transpose with J. The
roundoff tests substitute y² for z² and 1 for the half-tick offset, replace
t² with 10t in the computation and replace t² with t in the target.
The Gaussian mutations double the second exponent coefficient, reverse a
subtraction in the computation, tighten the exponential bound beyond the
argument estimate or reverse the second term of the target slope.
The pruning cases reverse the summand sign premise, reverse the strict
boundary premise or return true after a failed prefix comparison.
The geometric cases remove a radius factor, delete the positive acceptance
margin, ignore the atom count or drop the uncertainty of the threshold.
The switching cases reverse the distance numerator, flip the derivative
sign, weaken the minimum width or change the lower saturation to zero.
The reduction cases duplicate the left addition operand, subtract each term
in the target, omit the per-addition uncertainty or erase the negative branch.
Two permutation tests drop a row or demand identical rounded sums.
Three composition tests remove per-row error, require exact addition,
or omit the accumulation error in the final label.
Seven row mutations reverse the subtraction, replace the numerator,
reverse the sign condition, lower the exponential ceiling, shrink its
error bound, reverse the reciprocal difference or shrink the row bound.
Two square-root cases lower the rational upper bound to 1022 Å and
replace the real rounding allowance by 2⁻⁵⁵ Å.
Seven Cartesian cases tighten the exact and rounded square bounds,
duplicate an addend, omit the third axis, subtract a coordinate from
itself and narrow the intermediate and final radius bounds.
Six table mutations collapse a displacement to zero, tighten its row
bound, flip the response sign, reduce the table row allowance, replace
the stored term value by zero and remove the entire row uncertainty.
Five surface cases reduce the root and gap limits, replace one radius
in the target or calculation, and tighten the end-to-end error.
Twelve further tests change the two filter edges, admissible distance,
filter input, signed operations, carry recurrence, sign or machine bounds.
The [preflight](../tests/test_proof_sites.py) requires exactly one
source site for every mutation before invoking the kernel.
Nine expansion cases alter the index sum, multiplier, row, cross term,
axes, initial threshold, target squared distance or final decision.
Fifteen digit cases alter powers of two, chunk positions, remainders,
admissible shifts, index limits, field reconstruction, the hidden bit,
sign handling or the third coordinate.
Ten bounds cases alter the encoding factor, address limit, product,
multiplier, accumulation allowances or initial carry.
Five selector cases corrupt either threshold, accept the exclusion
branch, exchange the comparisons or duplicate a coordinate.
Nine array cases corrupt the coordinate order, filter test, address or
width bound, zero padding, initial threshold or carry.
Eight word cases alter the sign bit, four masks, the left shift bound,
the sign of the second coordinate or the final axis.
Seven cavity cases alter the uncertainty endpoints, threshold coefficient,
initial carry, squared radius, fast decisions or one spatial axis.
Twelve RMSD mutations corrupt the radius subtraction, coefficient cap,
bin addition, length-dependent sum, carry bound, initial carry,
floating accumulation, edge padding, local tolerance, error reserve,
early rejection and final choice of edges.
Six history cases drop a proposal, swap the state at the split, reverse
the ordering of minima, retain a duplicate or reverse the prefix test
in either the local rule or the composition.
Eighteen greedy cases corrupt the empty or guarded branch, identity
of a scanned pose, rejection condition, insertion, separation, coverage,
initial state, numeric threshold, Cartesian component, carry sign,
recursive scan, keep bit, trace construction, trace input, input order,
origin of retained keys or final specification.
Two public sign cases narrow the intermediate sum to signed 64 bits
or allow an out-of-range initial carry.
Five optimizer mutations corrupt the quadratic form, set the reciprocal
identity to zero, reverse descent, increase the Armijo constant tenfold
and reverse the sign of the BFGS correction. Three more mutations remove
the Fourier frequency, omit a harmonic from the sum or reverse the distance
sign in the cone derivative. The chain mutation interchanges
the old record and the candidate in the replay of a proposal. These
tests measure sensitivity of the checked proofs to the specifications. Executable
mutations are a separate acceptance step.
