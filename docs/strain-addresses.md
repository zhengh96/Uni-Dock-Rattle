# Checking torsion gradient stores

Verified CPU time is unmeasured. This is an address and field theorem for
one ordered pass of [torsion::apply_row](../physics/src/torsion.rs) with
a gradient buffer. The source baseline is `ae083595`. The examples use
synthetic data only.

## What a field comparison misses

Consider five sites, an initial gradient of positive zeros and a live
penalty with atom IDs 2, 0, 3, 1, in that order. Each returned triplet is
positive zero. Replacing the last address by 4 or omitting the last store
preserves every final binary64 word. The former address even passes the
array bound. Moving the first store into the preceding skipped row also
preserves the **entire flattened store stream**.

[StrainAddresses](../roundoff/src/StrainAddresses.antt) proves these
three failures of weaker checks in `wrong`, `missing` and `shifted`.
`flipped` keeps the addresses and changes the first stored x word to
negative zero. The record must fail even though the two zeros compare
equal numerically. The nonempty `received` and `witness` examples supply
the arithmetic receipts for a unit weight and zero rate, then use the
field theorem on the correct four stores. These examples exercise a local
arithmetic and routing model. No particular molecule is assumed.

## Evidence required

Supply three inputs independently, in the same pass order.

* The parsed quads give four original ligand indices for every penalty,
  including those skipped by the geometry guard.
* [StrainRows](../roundoff/src/StrainRows.antt) records the skip decision
  or the four arithmetic sites. Each site contains the index from which
  the old triplet was read and the seven words returned by
  `strain_write`. The last three are the new x, y, z words.
* A journal contains one group of committed stores per attempted penalty.
  Each store is its observed destination followed by three stored words.
  An observation must come from the actual write or an equivalent address
  and value trace. Copying fields from the arithmetic records into this
  journal would defeat the independence check.

`Inspect` compares each source index to its read index and each read
index to its store destination using natural-number equality tests. It
checks all three stored values by exact equality. A skipped row requires
an empty group, a live row requires four stores, and every input sequence
must end together. The address comparison remains necessary when a zero
increment leaves the old word unchanged.

## Conditional results

1. `aligned` derives [QuadLink](../roundoff/src/CartesianTailRange.antt)
   and ordered correspondence of the flattened stores to arithmetic
   entries. `execute` identifies replay of the recorded stores with
   [StrainSweep.final](../roundoff/src/StrainSweep.antt) for any incoming
   field. Replay depends only on recorded destinations and words.
2. `routed` adds successful input bounds checks against the full ligand
   count. It derives a bound on every recorded destination and an equality
   to the active source quads in order, including repeats. For every axis
   and weight the same sequence is the target list of the arithmetic
   increment history. This result requires no numerical estimate.
3. `finish` takes the existing sequential `StrainRows.Receipts`, tracked
   weight and initial field. For each site and component the replayed
   value equals the ordered binary64 fold from its incoming value and
   satisfies the existing real estimate with accumulated error. These
   numerical premises include the actual old-field reads, finite-room
   checks and local bounds for rates and Jacobian entries. This theorem
   on total fields does not itself require an array bound. Use `routed`
   on the same data before interpreting it as an array result.

The host must establish faithful source, arithmetic, read and committed
store observations, identical row boundaries, array lengths, and the
active or skipped decisions. Neither a Rattle output tuple nor the parser
establishes those observations by itself. Ordinary sequential writes can
reuse sites across rows. A staged correction also needs the four distinct
destinations and a valid sequential interpretation of its read receipts.
Failed provisional calculations produce no committed stores. A checkpoint
restore and replay introduce a slice copy and another pass. They need
separate reasoning and evidence. Energy-only calls and the disabled
strain branch have no such four-write requirement. This work changes no
runtime code and adds no evidence for host memory safety, capture fidelity
or the physical validity of a supplied rate.

## Reproduce

The module and seven controls are registered in the standalone audit.
Run from the project root in an isolated copy with the pinned toolchain and
`ANTT` set to an absolute path.

```sh
python3 -B -m pytest -p no:cacheprovider -q tests/test_strain_addresses.py \
  tests/test_strain_rows.py tests/test_strain_sweep.py tests/test_cartesian_tail_range.py
(cd roundoff && "$ANTT" report --no-cache src/StrainAddresses.antt) > addresses.json
```

The isolated Linux report checked 34 declarations with no holes, assumed
items or reuse. The native natural-number extension remains trusted.
Seven separate no-cache controls produced direct `TypeMismatch` errors
in the intended declarations. Two broke `execute` by comparing a read
index to itself or exchanging the x and y payloads. Interchanging the
second and third source IDs broke `plan`. The other four substituted the
valid sample into each negative example. A correct journal cannot satisfy
the asserted rejection. A skipped dependent declaration earns no credit.
