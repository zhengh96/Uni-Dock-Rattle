# A bounded receptor row from the parsed sequence

The [lookup proof](cartesian-grid-source.md) allows an arbitrary list of
IDs. With zero coordinates and IDs [0] it correctly predicts fallback
to [0], which would be unsafe to dereference. Use
`CartesianRoster.contact_row` when the output is consumed.

Coverage here refers to the cropped objective. If a trial ligand
atom leaves the box, an excluded receptor atom can be within 8 Å of
it. Equality of final scores on selected in-box poses would not
establish equality of search trajectories.

Start with one finite ordered sequence of pairs of atom kind and three
binary64 coordinate words. At index j the reference retains j exactly
when its kind is nonzero and its point is in the closed padded pocket,
using the [axis predicate](cartesian-pocket-mask.md). It preserves
coincident atoms and holes in the index set. Both the length argument
of the lookup and the index origin are derived here.

For a given ligand index, subject to the conditions below, AnTT proves

* The modeled roster from the actual axis answers is the reference roster.
* The ordered candidate IDs and success flag agree with the coordinate
  model, including successful empty buckets and failed lookups.
* Every returned ID is below the length of the sequence and satisfies
  the original mask at its own index. IDs are distinct.
* For any traversal journal satisfying `Run` for this batch, the visited
  keys equal the original retained row filtered by exact squared
  distance strictly below 64 Å², in order.

The bounds proof first shows that the ordered bucket is a subsequence
in the sense needed here, namely that every member was in the roster.
It then uses the mask positions and a strict length bound. No successful
lookup assumption is needed for the bound. The zero-length case excludes
every ID.

## Conditions and remaining obligations

`Aligned` identifies the point words at each position. It cannot detect
swapping the kinds of coincident atoms. The parser and topology builder
must supply the same ordered sequence, type information, and equal-length
site and coordinate arrays. The model assumes the reached pocket and
grid calls meet their respective contracts, including the coordinate
domain of [the conversion](cartesian-grid-cast.md) on each reached axis.
The ligand index, preparation of each pair and host memory accesses
require their own evidence. The theorem neither constructs a journal
from execution nor bounds the total objective or its gradient.

## Checks and adversarial review

Run `bash scripts/ci.sh proofs` and `bash scripts/ci.sh development`
on the pinned Linux setup. At 56a29a3 the direct module check covered
14 declarations without holes. Four changed statements produced
`TypeMismatch`. Two strengthened bounds produced `TacticRefused` in
the named theorem. A semantic witness for both uses one nonzero atom
at the origin of a pocket with bounds ±4 Å, index origin zero, and a
query at (-13,0,0) Å. Fallback preserves index 0. The changed conclusion
requires 1 < 1. The arithmetic tactic's printed model alone need not
realize all the structural premises.

The development test
`pocket_roster_preserves_original_indices_and_distinct_coincident_atoms`
parses a sequence and checks lookup on both edges and fallback. Substituting
compact positions for original indices fails the test. This is a host
regression and carries no verified CPU-time credit.
