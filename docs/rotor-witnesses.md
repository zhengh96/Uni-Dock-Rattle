# Machine checking grouped rotor receipts

Verified CPU time is unmeasured. This replay uses the eight previously
exposed synthetic RD3 packets from UDR-ROTORCALLS01 at `92fa062f` and
the proof library at `8c1fb10a`. Both revisions have the same topology,
kernel source, physics specification and generated rotor contract.

## Independent inputs and observations

The [generator](../bench/rotor_witnesses.py) accepts eight fixed request
hashes. It reads ligand kinds and binary64 position words, derives symmetric
adjacency from the bonds, and imports the four torsion indices, ordered
mobile writes and exclusions directly from RD3. It checks this input
against the diagnostic site and topology records, including axis overrides.
The request reader supports just the one-ligand layout of these packets.

The proof uses the recorded groups, argument and result bits, appended
keys and final stdout pairs as **separate literals**. For each successful
request the [AnTT](../roundoff/src/RotorRefine.antt) obligations check

1. All and only the ordered live index pairs are present, including
   empty groups for suppressed calls.
2. Each group's skip bit equals the exclusion predicate and its own
   append list equals the replay of that group's responses.
3. `Run` checks each encoded argument against the rotor state and each
   returned bit against the extracted `rotor_split` contract. Calls end at
   the first hit, or after exhausting the rotor list.
4. [Pushes](../roundoff/src/CartesianReceived.antt) consumes the entire
   append stream. A separate equality binds it to the final returned list.
   `prepared` and `emitted` then give the closed equality
   `IntraPrepared.build sites neighbors exclusions raw ≡ some returned`.

For the duplicate mobile write, both hosts must exit 2 with the expected
diagnostic, no groups and no stdout. Its closed theorem gives `none`.
The failure code and text are checked in Python.

## Reproduce

Use the pinned AnTT toolchain with a disposable copy of this checkout.
The capture command at `b59cb4bb` produces the input directory in a
separate checkout. It also accepts external plain and observed executables.
Preserve the executable and build identities separately for each arm.

```sh
# In the capture checkout, or start with a retained CAPTURE directory.
python3 -B -m bench.rotor_calls capture "$CAPTURE"

# In the proof checkout, using an absolute CAPTURE and checker path.
PIN=7e33a03121b77d516c958a3b437b34a31fbbd0ba4753a6b8d93e23a84ad18d3b
python3 -B -m scripts.gradient_binding --check
python3 -B -m bench.rotor_witnesses digest "$CAPTURE"
python3 -B -m bench.rotor_witnesses emit "$CAPTURE" "$PIN" witnessed
(cd witnessed && "$ANTT" report --no-cache src/Lib.antt) > report.json
python3 -B -m pytest -q -p no:cacheprovider tests/test_rotor_witnesses.py
```

Each request contributes its input and both copies of stdout, stderr and
exit status. The digest is SHA-256 of Python's sorted JSON object mapping
these 56 relative paths to SHA-256 hex strings. Use a separately retained
pin. Computing a fresh digest of an unknown archive cannot authenticate it.
The digest excludes metadata, including `sources.json`. Compare build and
instrumentation records independently even when native bytes reproduce
the same protocol digest.

Require success of the **whole** module, including every local group. Check
the generated source hash, an accepted verdict, no holes, assumptions or
reused declarations, and kernel checks for all declarations. The AnTT
native natural-number extension is trusted. In the development replay
the generated `src/Lib.antt` digest was
`af2f94b0ce3759af863d224a15c2f9c1365b6c046dbb716c6abda99e0e6a77cb`.
All 228 declarations passed with zero holes, assumed items or cache reuse.
The seven successful packets contain 66 groups, 23 exclusions, 64 calls
and 20 appends.

## Negative controls

Use a fresh copy and a separately computed control digest for each
deliberately changed panel. Reusing the positive pin rejects the bytes
before the checker sees them. Only direct `TypeMismatch` diagnostics in
the named declarations count below.

* The compiled development fault replacing `left == 1` with `left != 0`
  preserved every stdout. It changed the mobile bit for an axis site.
  The five `*_run` proofs with calls failed. The five dependent
  `*_prepared` declarations were skipped.
* In a copy of `sparse/observed.err`, move `push 0 0 4` from immediately
  after `call 1 11101` to immediately before `group 0 4 0`. This assigns
  the append to the excluded pair (0,3). The calls, flattened pushes and
  stdout are unchanged. All global proofs including `sparse_prepared`
  still pass. The only failures are `sparse_group_0` and `sparse_group_1`.
  The control digest is
  `a1f9ecead3b0ca36345e852dc4c8d6004878c00d15922ead99c6548d5afbed9a`.
* Inverting kernel results in a development build changed three outputs,
  so emission stopped at the plain-host comparison. In a separate mixed
  control, only the sparse trace came from this build. It preserved both
  output keys despite an earlier hit on (0,4). The other changes below
  are synthetic edits, one per request. Together they gave eight direct
  failures and five skipped dependents.

| Changed receipt | Rejected declarations |
| --- | --- |
| Sparse result inversion | `sparse_run` |
| Flip the first skip flag in walk | `walk_group_0` |
| Delete the empty (0,3) group in reverse | `reverse_enumerated` |
| Add `call 0 11000` to the first no-rotors group | `no_rotors_run` |
| Reverse the endpoints of the first override push | `override_group_2`, `override_pushes`, `override_readback` |
| Swap both hosts' first two returned pairs in unexcluded | `unexcluded_readback` |

## Scope

The checker trusts capture fidelity, Python's conversion of fixed RD3
fields and event order into literals, and the mapping to the reviewed
Rattle contract. Identical argument and result streams cannot reveal
which physical call produced them. The proofs concern these static pair
lists. Coordinates are preserved as input words but pair preparation
does not test geometric validity or calculate energy. No pose-specific
execution, compiler correctness, docking quality or timing follows.
