# First maximum among explicit hydrogen directions

[DirectionFold.explicit](../roundoff/src/DirectionFold.antt) covers the
nonrotatable, nonempty explicit-hydrogen loop of
[`donor_direction`](../physics/src/score.rs). The input order is the
site's hydrogen order, including repeated indices. The seed has no
attachment. Its weight and all nine gradient components are +0. The empty list in
the induction describes zero iterations. The caller's separate no-H
branch returns a constant **one** before reaching the loop.

`Candidate` contains a direction and an index. A direction contains
the represented weight and the complete donor, hydrogen and acceptor
gradient vectors in that order. `Replies` has one Boolean per entry.
`Calls` requires the [native comparison](../physics/src/lib.rt) of
that entry against the incumbent produced by previous replies.
`realizable` constructs a consistent reply stream for every input.

For finite binary64 weights, `prefer` proves that replacement occurs
exactly on strict improvement in the rational order of the represented
numbers. `fold` proves the following for any finite initial weight.

* The output weight is finite and dominates both the initial weight
  and every candidate.
* Either the complete initial result is retained or the winner strictly
  beats it. In the latter case `First` identifies a candidate with that
  entire direction and attachment and requires every earlier weight to
  be strictly lower.

Consequently the seed survives exactly when no candidate is positive.
In particular a list containing only signed zeros leaves all three seed
vectors unchanged and attaches no hydrogen. There is no tolerance for
near ties. Even the smallest positive binary64 subnormal beats zero.

## Scope and controls

The caller supplies the ordered candidates, their correspondence to
the live array and the actual comparison replies. The argument assumes
the calling convention preserves each comparison's operands and Boolean
and the host copies the whole selected record. The proof covers neither
the foreign function interface nor the floating-point environment of a
particular executable. It adds no arithmetic error to the represented
weights. An ordering of unrounded geometric responses, correctness of
each gradient, rotatable donors and reverse-role selection are separate
obligations.

The [six controls](../scripts/proof_audit.py) distinguish equality from
improvement, a stale incumbent after weights ½ and ¼, a discarded
gradient, the wrong attachment on equal maxima, an attachment at
signed zero and a dropped positive subnormal. The unequal gradients
in `first_tie` are synthetic payloads for testing identity.

With the matching generated binding, run

```sh
(cd roundoff && "$ANTT" report --no-cache src/DirectionFold.antt)
python3 -m pytest -q tests/test_direction_fold.py tests/test_proof_sites.py
```

With the generated binding from `6ab88b3`, the uncached report accepted
32 declarations and checked 258 imports using the existing native
natural-number extension. The six mutated copies each failed directly
at the intended declaration in a separate uncached negative report.
Five Python tests passed. Verified CPU share for this change is unmeasured.
