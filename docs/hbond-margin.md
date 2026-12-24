# RR-02-UDR-GAP · Hydrogen-bond radial partial at the exact separation

[radial_from_geometry](../roundoff/src/HbondMargin.antt) starts with
six canonical finite binary64 coordinates bounded in magnitude by
16,384 Å, exact squared distance below 64 Å² and two represented
atomic radii in [17/16, 5/2] Å. The term also requires the
[add_hbond input bounds](hbond.md) on weight, direction, incoming
energy and incoming slope. The theorem consumes the four
`displacement2` clauses, the three `contact_surface` clauses on that
returned square and the six `add_hbond` clauses on that returned gap.

Let x be the real Euclidean distance between **stored** centres minus
the real sum of stored radii, and d the represented gap. The proof derives
|d − x| ≤ ε = 2⁻³⁷ Å. The lower knot L is exactly −3152519739159347/2⁵² Å.
The ramp has slope 1/L. At both knots the selected slope is zero.

Either y = x or y = d can certify agreement.

| Branch | Sufficient margin on y | Possible when only x is known |
| --- | --- | --- |
| Full | y + ε ≤ L | x ≤ L + ε |
| Ramp | L + ε < y and y + ε < 0 | L < x + ε and x < ε |
| Off | ε ≤ y | 0 ≤ x + ε |

With a margin, both x and d lie in the certified branch. For its
slope G the error in output 1 is at most 2⁻⁴² and the error in
output 5 against s + w G c is at most 2⁻⁴¹. Here s, w and c are
the represented incoming slope, weight and fixed direction factor.
Without a margin the same two bounds hold around one common member
of the possible branches. The right column gives necessary conditions
for this member. It need not be the branch at x.

[Two exact witnesses](../roundoff/src/HbondMarginExamples.antt)
have x strictly inside the ramp and d exactly at a knot.
Each has |d − x| = 2⁻⁵² Å and an error above 1 in the radial partial
for s = 0, w = c = 1. The upper witness exercises the standalone term.
The [contact caller](../physics/src/lib.rt) skips it at d = 0 and
retains the input slope. Eligibility, branch reachability in a docking
run, coordinate derivatives of the direction factor and prior error in
s are outside this result. The increment identity holds within one
branch and makes no differentiability claim across a knot.

With the pinned checker in `$ANTT`, run from the project root

```sh
(cd roundoff && "$ANTT" report --no-cache src/HbondMarginExamples.antt)
python3 -m pytest -q tests/test_hbond_margin.py tests/test_proof_sites.py
```

The [proof audit](../scripts/proof_audit.py) checks both strict
inequalities, a missing uncertainty interval, a dropped incoming
slope, a repeated radius and both counterexample inputs. Each
counterexample mutation moves one radius by one binary64 step so
that x reaches the knot while d stays fixed. This removes the jump.
