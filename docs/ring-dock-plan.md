# RINGDOCK01 · one exposed production request

Verified Rattle CPU time share is unmeasured. This UDR-R1 development
regression is a numerical and wiring check using one previously examined
Astex 1G9V input. The search, the exposed aromatic assignment and
RINGGEOM01 are known. No new search outputs have been examined for this
plan. Do not infer ranking quality, population effects, speed or a
certified gradient.

## Identity and controls

Use the archived plain request with SHA-256
`31242398d6d6d95c8849455b97bb16b09eee143a2769a58dc6a58c8ce5d50275`.
Keep all molecular input private. Check a single ligand, six distinct
aromatic heavy sites linked in the closed zero-based order
7, 8, 9, 10, 12, 11, no previous anchors, rings or selected poses.
Compute the exact average of the six stored binary64 positions, add
(1/4, −1/8, 3/8) Å and round each target coordinate once to binary64.
Use normal (1,2,3) and strength 1. Only change the first line and the
single ring declaration. Use the following header.

```
DOCK3 1 1234567 1 2 6 1 0 0 1.0 5.0 1 1 0 0.0 0.3 align 30.0 3.0 1.0 0 0 0 0 0
```

Run each configuration once per build, in order, single worker,
60-second external timeout, no retry.

1. **align** adds the ring and enables alignment.
2. **no** substitutes only the mode token. Ranking still computes the
   ring column. Bias must be zero. Hydrogen placement can differ.
3. **empty** uses the same align header without the ring. This isolates
   the ring from the mode-dependent hydrogen placement.

Use the official dock programs at `141340b8` and `f0d43fcc`. Require
successful build exits, exact revisions, independently supplied image
digests and equality of each observed image and dock verdict. Pin the
sorted SHA-256 inventories of dock, gaussian, kernel and physics to
`900714f927e82965b5fe080bb371f852f47481e073e91d404bf7f976fb2332df`
and `f6061b6fc9f93e21a53d7c32d4ae691d27bf5ab17d3f9e07f9c050f01986a452`
respectively. Exclude the previously proposed cis-rate intervention.
It compiled modified lib.rt and torsion.rs, so it cannot serve as this
baseline. Record any changed program or unavailable identity as a failure.

## Decisions

Require identical input and complete stdout bytes across builds for
each configuration, exit zero and empty stderr. Require exactly one
complete pose with finite scores, coordinates and per-heavy-site rows,
and no force-field output. Require at least one ring coordinate to
change between align and each control in each build. Distinguish this
condition from any change limited to hydrogens.

Independently evaluate the alignment on each returned pose carrying a
ring. Use uncentered projected signed double areas, the squared dot with
(1,2,3) divided by 14 times the squared area norm, and the decreasing
logistic of centroid distance to the rounded target. Use rationals for
stored geometry, 90-digit decimal arithmetic for sqrt and exp, and
repeat at 120 digits. Require active area, nonzero negative ring energy,
agreement of the two references within 10⁻⁷⁰ and agreement with each
reported ring value to absolute error 2⁻³⁶. In align require the bias
and ring words to match. In empty require zero for both columns. Retain
the raw requests, replies, status records and adverse outcomes. A
matching finite sample cannot identify the path of each internal write.
