# Explicit donor weights and the reverse-role stop

[DirectionBound.response_range](../roundoff/src/DirectionBound.antt)
proves that the represented weight is finite and lies in [0, 1] for
every finite represented cosine and the actual weight postcondition.
An absolute error bound of 2⁻⁴² alone would admit 1 + 2⁻⁵².

The implementation returns one at or below the stored lower knot and
zero at or above zero. Between them, the exact numerator lies between
zero and the exact width. The binary64 width is positive and represented
exactly. Monotone rounding keeps the computed numerator in that interval.
The exact quotient of the two computed operands therefore lies in
[0, 1]. Both endpoints are representable, so rounding the division
preserves the interval, including subnormal results.

## Composition

* `from_vectors` derives finiteness of the returned dot product from
  six canonical finite components of magnitude at most two. It uses
  slots 0 and 1 of the same [explicit_direction](../physics/src/lib.rt)
  result. It needs no margin from a knot.
* `Sources` associates each candidate with this vector call or the
  constant-zero result of the degenerate-ray branch.
  `explicit_safe` derives the [first maximum](direction-fold.md) on a
  nonempty list and gives the range and
  [Safe](../roundoff/src/DirectionRoles.antt) for that same result.
  `early_explicit` uses a false reverse-gate receipt and a finite
  incumbent to rule out a strictly better eligible reverse response.
* `no_hydrogens` treats the nonrotatable donor without hydrogens as
  constant one. Its output differs from a nonempty all-zero fold.

For a skipped role the list is counterfactual. The conclusion holds for
every consistent comparison stream, and `DirectionFold.realizable`
constructs one. No physical comparison calls are claimed for that role.
The caller still supplies the actual site order, input vectors, choice
of the degenerate branch and correspondence of weight slots to candidate
records. This proof does not address the rotatable cone, gradient
accuracy or unrounded geometric rankings.

## Distinguishing inputs

Opposite unit rays give a saturated response of one. In the machine
witness the fold must replace its zero seed and attach hydrogen 7.
The same candidate would tie a unit seed. A cosine of −1 cannot itself
stand in for the response. Halfway up the ramp the partial is negative
and cannot stand in for the weight. For reverse eligibility, use an
acceptor-only ligand and a donor-only receptor with a zero incumbent.
Exchanging roles would incorrectly allow a stop before a unit response.

Run the focused checks from the project root with the pinned checker.

```sh
(cd roundoff && "$ANTT" report --no-cache src/DirectionBound.antt)
python3 -m pytest -q tests/test_direction_bound.py
```

At `3955395` the focused report accepted 23 declarations with 313
checked imports and the native natural-number extension. Three Python
checks passed. Seven isolated negative variants failed directly at their
intended declarations. Verified CPU share is unmeasured.
