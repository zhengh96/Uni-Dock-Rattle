# Search wall energy and subgradient

Run `python -m scripts.gradient_binding --check`, then
`bash scripts/ci.sh proofs` and `bash scripts/ci.sh rattle`.
The production `Pocket::wall` passes its coordinates and bounds to
`box_wall`. The Rattle compiler checks the word-level expressions at
every slope. Search uses slope 10. The bounds below concern this slope.
The same code also serves the feasibility and final scoring passes
with different slopes.

## Mathematical claim

For point p and closed faces lo ≤ hi, let D(x,l,h) = max(l−x,x−h,0).
The reference energy V(p) is 10 times the sum of D across the three axes.
The coordinates and faces are the real values of the stored binary64
words. Each word must satisfy `Distance.Coordinate`, including finiteness,
representation validity and magnitude at most 16384. The chosen slope is
exactly 10. Each closed interval includes its endpoints, even if they
coincide.

For any q in real three-space, the returned gradient g satisfies
V(p) + g·(q−p) ≤ V(q). On every axis in its closed interval the returned
word is positive zero. Strictly below and above, the native expressions
select −10 and +10. This inequality concerns the convex real energy.
It makes no smoothness assumption at the faces and gives no derivative
of the rounded energy as a function of machine coordinates.

## Binary64 error budget

The ordered sum starts at +0. Each violated face contributes a subtraction
followed by addition to the unscaled prior. An interior or tied coordinate
preserves the prior word. A single multiplication by 10 follows the third
axis. The standalone axis lemma assumes |prior| ≤ 65538. The box proof
establishes successive bounds 32769, 65538 and 98307 from the inputs.

| Stage | Absolute error per occurrence | Count |
| --- | ---: | ---: |
| Face distance | 2⁻³⁸ | at most 3 |
| Addition to prior | 2⁻³⁷ | at most 3 |
| Final multiplication by 10 | 2⁻³⁴ | 1 |

The propagated error is bounded by 106 × 2⁻³⁸ < 2⁻³¹. The proof states the latter limit. Each later accumulator addition needs its own rounding term.

## Counterexamples

* For a zero-width box, (1, 2⁻⁵³, 2⁻⁵³) yields 10. Moving the one to
  the last axis yields 10 + 2⁻⁴⁹. The two exact real energies coincide.
* At −0 on [0,0], an incoming −0 is preserved and the derivative is +0.
  At −2⁻¹⁰⁷⁴ the derivative is −10 and the scaled penalty is 5 × 2⁻¹⁰⁷³.
* For a = 16384 and b = −2⁻³⁹ the rounded difference is 16384. This
  refutes a uniform 2⁻⁴⁰ subtraction budget on the specified domain.
* The abstract composition lemma cannot use 2⁻³² given the four
  independent error bounds. Set all three distances to zero and take
  successive increments of 3 × 2⁻³⁸, then a scaling residual of 2⁻³⁴.
  These residuals witness the insufficiency of the premises alone.
  They do not describe an actual floating-point execution on zero gaps.
