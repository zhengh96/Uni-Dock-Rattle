# Rotational separation for internal contacts

UDR-INTRASET01 covers the torsion filter in
[internal_pairs](../physics/src/topology.rs#L225). For a pair of original
ligand indices, at least one **single** torsion must satisfy both conditions.

1. Neither index is one of the two central atoms of that torsion.
2. Exactly one index belongs to that torsion's original mobile list.

An axis veto applies only to its own torsion. A mobile list may include
either central atom. This is a topological eligibility rule. It does not
guarantee an actual distance change, for example when a third site lies
on the axis geometrically.

## Interface and guards

[IntraRotor](../roundoff/src/IntraRotor.antt) represents a `Rotor` by
`(t.atoms[1], t.atoms[2], t.mobile)`. Use all rotations from
[graph preparation](../physics/src/input.rs#L159), before the host
divides them into search and force-field-only lists.

* `correct rs i j` proves `separated rs i j ≡ true` if and only if
  `Exists rs i j`. A witness gives the original rotor, membership in
  `rs` and the two conditions above. The specification has no state
  table. The executable model fills a fresh zero array for each row,
  writes 1 at each mobile index, then overwrites both axis positions.
  The final labels −1, 0 and 1 use `none`, `some false` and `some true`.
  Only unequal, nonnegative labels from the same row pass.
* `guard n r` connects the sequential read-before-write checks to
  bounded mobile indices, distinctness within that list and valid axis
  indices. Mobile writes happen before the axis overrides, so a
  duplicated central atom in a mobile list is invalid.
* A `Raw` value contains all four indices and the mobile list.
  `prepare n ts` characterizes successful preparation of **every** row.
  `host n ts i j` equates an affirmative `query` to `Legal n ts` and
  `Exists (project ts) i j`. A malformed row anywhere produces `none`,
  even after an earlier row would separate the pair. A valid empty
  list produces `some false`.

The arrays are mathematical functions on the naturals. The host
comparison applies at `i < j < n` with matching array lengths and a
faithful input transcript. The total logical predicate on its own
does not certify valid memory reads. `Legal` models the checks in
`internal_pairs`; the parser's additional distinctness check on all
four dihedral indices, valid neighbors and exclusions, graph structure
and physical validity remain separate. The model merges preparation
errors into one absent result. The Rust tests also check error strings.

To construct the full key list, the caller still needs the two nonzero
kinds, the neighbor or explicit exclusion rule and the original nested
index order. The short-range distance decision is later. This module
alone does not identify the complete keys consumed by the Cartesian
evaluation.

## Controls

For five sites use rotor L with axes (0,1) and mobile [0,3], and R with
axes (1,2) and mobile [0]. L alone admits (2,3) and (3,4). R admits
(0,4) even though L vetoes it. Repeating L does not duplicate a pair.
The following cases distinguish the eight altered mathematical claims.

| Target | Discriminator |
| --- | --- |
| `written` | Index 3 is in L's mobile list. Its flag after the mobile pass is true. |
| `correct` | L splits (2,3) and cannot split (2,2). |
| `guard` | Axes (1,5) with five sites fail. Checking (1,1) instead loses the upper bound on 5. |
| `host`, `late_failure` | A separator for (0,3) followed by a fourth index of 5 fails the entire preparation. |
| `axes` | Index 0 in L is overwritten by −1 despite membership. |
| `multiple` | The later R is needed for (0,4). |
| `duplicate` | With axes (1,2), [2,2] fails the second write while [2,3] succeeds. |

[The development probe](../tests/test_intra_rotor.py) calls the
unchanged Rust topology routine on five synthetic carbon sites without
bonds or exclusions. This isolates the predicate. A Python set oracle
checks the returned ordered pairs for 20 ordered axes times 32 mobile
masks and 32² combinations across two overlapping rotors. Additional
cases cover empty, repeated and reversed rows, malformed indices and
duplicate writes. The sites share coordinates deliberately. The probe
does not assess molecular quality.

In disposable exports the probe detected all five host edits below.

| Change in `topology.rs` | Observed difference |
| --- | --- |
| Omit the first axis override | L additionally admits (0,2) and (0,4). |
| Omit the second | L additionally admits (1,3). |
| Inspect only the first rotor | [L,R] loses (0,3) and (0,4). |
| Validate only the first three dihedral indices | A bad fourth index after a separator returns two pairs instead of the invalid-dihedral error. |
| Remove the duplicate mobile check | [2,2] produces an empty list instead of the invalid-mobile error. |

## Recheck

In the pinned Linux environment, register `pub mod IntraRotor` in
`roundoff/src/Lib.antt` and use the directed entries in the proof audit.

```sh
python3 -B -m pytest -q tests/test_intra_rotor.py tests/test_proof_sites.py
(cd roundoff && "$ANTT" report --no-cache --no-advice src/IntraRotor.antt)
```

The focused report at `2fb44fce` admitted 50 declarations with no holes
or assumed theorems and the native `nat` extension. All eight final
single-statement mutations failed directly with `TypeMismatch`. The
five development tests and 21 proof-site and skill tests passed. The
probe compiles the development translation of scalar dependencies. No
new native build, production runtime or CPU share was measured.
