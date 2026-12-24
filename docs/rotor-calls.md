# UDR-ROTORCALLS01 · grouped rotor decisions in ligand preparation

Verified CPU time is unmeasured. This is a non-blind synthetic diagnostic
of the preparation step at `8322a2db`. The sparse example and the chain
patterns were already known from the rotor proofs and topology tests.

## Plan before capture

Use the same RD3 packet for the unmodified host and the instrumented
copy. Check the exit code, coordinate words, site kinds, adjacency and
ordered output keys against the input. Account for every live pair in
original index order, including the empty group on an exclusion. Verify
the four arguments, result and ordinal of every call and every actual
append. Require the exact short-circuit prefix. A missing record, an
unexpected error, an unrecognized source or any discrepancy fails the
run. Retain failed trials separately.

The fixed panel consists of the five-site proof witness with and without
the reversed exclusion, a seven-site chain through a masked vertex, the
chain with an explicit override and with its two rotor orders, the chain
with no rotations, an entirely masked input and a late invalid mobile
write. The last case must fail before any query in both arms.

Use counts of visits and calls avoided after early termination as work
diagnostics. No timing, search quality, held-out inference or native
compiler verdict follows from this panel. A correct final list can
conceal a missing call, a stale argument or a reordered prefix. The
negative controls must detect such changes even with unchanged output.

## Replay

Use the project's pinned development environment on one CPU. All output
paths for new captures must be fresh.

```sh
python3 -B -m bench.rotor_calls capture "$NEW" > "$NEW.summary"
python3 -B -m bench.rotor_calls replay "$NEW" > "$NEW.replay"
cmp "$NEW.summary" "$NEW.replay"
python3 -B -m pytest -p no:cacheprovider -q tests/test_rotor_calls.py
```

The [development runner](../bench/rotor_calls.py) copies the host
modules into two new directories. It uses the existing Rust preview of
the kernel bodies and the same [entry point](../bench/rotor_calls.rt)
for both arms, adapting the return type of main for rustc. The driver
parses one ligand through `physics::input::parse`. Its stdout contains
the ligand size and torsion count, each kind, three binary64 coordinate
words, neighbor order and the final pairs. No energy calculation runs.

For a separate Rattle build, substitute the entry point in a private copy
of the enumeration probe in each arm. Use the original topology in one
and the generated file in the other.

```sh
python3 -B -m bench.rotor_calls instrument physics/src/topology.rs "$NEW_RS"
python3 -B -m bench.rotor_calls capture "$NEW_PAIR" --plain "$CLEAN" --observed "$TRACED"
```

Each case directory contains the RD3 request, exit status, stdout and
stderr for both arms. Replay regenerates the eight requests and checks
each expected file byte for byte. The accompanying `sources.json` records
binary fingerprints and local source hashes for provenance. It is not
an attestation of the source or verdict of externally supplied binaries.
Preserve their build records and a separate trusted archive digest.

## What is checked

The independent reference reconstructs adjacency from bonds, removes
kind-zero sites from the candidate list and retains them as possible
intermediate vertices on one-to-three-hop walks. A nonempty explicit
exclusion list overrides these walks. Each rotor cut is a partition of
the sites outside its two central indices, obtained from the raw mobile
set. The existing [set oracle](../bench/cartesian_enumeration.py) checks
the complete ordered output separately, without short-circuit evaluation.

In the observed stderr, `rotor`, `mobile`, `state` and `exclude` describe
the input and the final state labels. Every `group i j skipped` begins a
new group in [RotorRefine.Run](../roundoff/src/RotorRefine.antt). Each
`call` records the zero-based rotor ordinal followed by the four argument
bits and result bit. `push` reads the position and key back from the
vector after appending. This checks the sequence required by
`CartesianReceived.Pushes`. Empty groups matter even when the whole
input makes no kernel calls. `end` gives the number of pushes. The
malformed case fails before groups are produced.

## Development results

At `92fa062f` the two arms returned identical status and stdout on all
eight requests. The independent reference accepted every file. A second
capture reusing the development binaries via the supplied-executable
interface reproduced the same summary. The summary SHA-256 was
`b3ca840065338e9ddbdff3786c461447bdd0a656164e2f14f08d6ac88c764143`.

| Case | Live groups | Excluded | Calls | Avoided after a hit | Appends | Exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| sparse | 3 | 1 | 3 | 3 | 2 | 0 |
| unexcluded | 3 | 0 | 5 | 4 | 3 | 0 |
| walk | 15 | 10 | 7 | 3 | 5 | 0 |
| override | 15 | 1 | 25 | 3 | 5 | 0 |
| reverse | 15 | 1 | 24 | 4 | 5 | 0 |
| no-rotors | 15 | 10 | 0 | 0 | 0 | 0 |
| empty | 0 | 0 | 0 | 0 | 0 | 0 |
| invalid | 0 | 0 | 0 | 0 | 0 | 2 |

Calls plus avoided calls equal the nonexcluded group count times the
number of rotors. Reversing the two rotors in the override case saved
one call at unchanged output. No order change is proposed.

Four separately compiled faults were detected on all five cases with
calls. The first three preserved every stdout. They bypassed the kernel
on rotor zero using the old label comparison, passed `left != 0` in place
of `left == 1`, or reversed the enumerated iterator. Inverting each kernel
return changed only the three chain outputs with rotors. An initial
expectation that this last fault would alter the sparse output failed.
The first miss became a hit for (0,4), and a later rotor rescued (3,4).
The [compiled regression](../tests/test_rotor_calls.py) preserves this
counterexample. All four faults remain invisible on the three zero-call
paths, which have their own missing and extra record controls.

This experiment measures agreement on synthetic inputs. It trusts the
instrumentation and host compiler. It does not certify an arbitrary
trace, the underlying chemistry, actual docking speed or a production
executable.
