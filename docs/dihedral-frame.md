# Dihedral frame in the Cartesian objective

The [total function](../physics/src/lib.rt) `dihedral_frame` consumes
four positions in Å, in penalty order. For points A through D, define

$$
u=B-A,\quad v=C-B,\quad w=D-C,\qquad a=u\times v,\quad b=v\times w.
$$

The ordered outputs are u, v, w, a, b and the three squared norms of
v, a and b. Round each difference to binary64, each product of the
oriented minor separately, then subtract. Square each component and
add from x through z in that order. The last return is true if **any**
of the three squares is strictly below the stored value
$2028240960365167\cdot 2^{-104}$. This is a numerical threshold in
Å² for the axis and Å⁴ for the normals. The same decimal literal in
the two units is a convention of the model. A derivative of the
continuous angle at a degenerate geometry need not exist.

[DihedralGuard](../roundoff/src/DihedralGuard.antt) derives the
classification of the three represented squares from the generated
[19 clauses](../roundoff/src/GradientNative.antt), assuming finite
squares. Every skipped decision has a strictly short member. Every
retained decision has all three members at or above the threshold.
Equality alone does not trigger a skip. With the same four indices and
the same positions for all input relations, `finish` composes that
classification with [the strain folds](strain-ramp.md#joint-energy-and-force-histories).
Each retained decision contributes one energy and four gradient writes.
The statement requires the input index correspondence, native receipts,
local references, finite operands and bounds of those folds. There is
no derivation yet of the full list of penalties, index range, atan2,
period reduction, Jacobian, or rate error from the input geometry.

## Guard and order counterexamples

* In [borderline](../bench/strain_panel.py), let z be binary64(8e−9)
  and y be either binary64(6e−9) or the immediately preceding word.
  The exact squared sums for the stored components fall on opposite
  sides of the stored threshold. The staged results both equal the
  threshold. All three isolated guards pass these ties on the native
  probe. Half-scale inputs skip. A statement about exact geometric
  degeneracy needs an additional separation argument.
* In the asymmetric case the normals are (1,−10,7) and (19,17,−5).
  Their dot product is −186 and the scalar triple product of u,v,w
  is 69. The signed angle is atan2(69√14,−186). The development test
  checks its sign and value. The native probe checks the score and
  both endpoint gradients independently.
* In the initial model, changing `rows (take f t ∷ ds)` to emit a
  skipped row passed the checker. Both the required calls and the
  conclusion used that projection. Independent `energies` and
  `changes` now start from the decisions and input site IDs. The same
  edit fails directly in `scores`. Seven formal mutations give direct
  type mismatches. The retained failure shows a specification defect
  and gives no evidence of such a deletion in the engine.

## Native evidence

The 00e0758 physics sources built with Rattle 3237c149 and verified
dependencies. The recorded compiler SHA-256 is
`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`.
The new probe
`c1fffd49e7b80bc31805e2b276439578672c2bc3bf9597e00fe19fc3646ee00a`
matched the 2a4fcfb probe in all 450 reported fields of 33 synthetic
requests, including signed zeros. The first three historical systems
in the [observation plan](dihedral-observation.md) produced identical
responses to the 73af660 control with default and inner-wall settings.
All eight new native mutations failed at their designated clauses.
The inventory on this branch is relative to its parent. Later integration
must retain the separate anchor and wall controls from main.

The three default runs were also replayed with
[these breakpoints](../bench/dihedral.gdb) on the same recorded ELF.
Each first frame was active. The two caller addresses, stack, thread,
ordered first penalty indices, coordinate copies and all outputs agreed.
Each case yielded a closed declaration for the same input and return
words. All three passed AnTT with 159 dependencies per file, cache
disabled and only the nat extension. The separate Python replay
rejected all 57 individual output changes. The instruction map,
debugger and compiler remain trusted. The three observations provide
no estimate of runtime share, branch frequency, accuracy or speed.

## Reproduction

Run the ordinary `scripts/ci.sh development` and `scripts/ci.sh proofs`
checks. Follow [the native driver](../scripts/native_pair.py) to build and
verify the kernels. Run `python3 -B -m bench.strain_panel "$PROBE"` with
the resulting enum_probe. A different ELF requires a new instruction
review before attempting debugger capture. For the pinned ELF follow
[the capture plan](dihedral-observation.md) in a new private directory
with dock, request and ordinary response in files named `dock`, `request`
and `ordinary`. Run each default case separately.

```sh
(cd "$CASE" && { status=0
    timeout 240 gdb -nx -batch -x "$SCRIPT" --args ./dock >gdb.log 2>&1 || status=$?
    echo "$status" >gdb.exit
    test "$status" -eq 0
})
python3 -B -m bench.dihedral_trace "$CASE" >"$CASE/audit.json"
```

Keep the code, image and records in separately verified storage.
Arithmetic alone also accepts a consistent substitution of zero
coordinates, zero outputs and a skip. Replay checks all nine files
against an independent SHA-256 manifest. Supply the original trusted
digest and the relative directory name in that manifest.

```sh
python3 -B -m bench.dihedral_trace "$CASE" --receipt "$MANIFEST" "$DIGEST" "$MEMBER"
```

In a clean, disposable copy of the same proof project, put the generated
`ObservedFrame.antt` in `roundoff/src` and add `pub mod ObservedFrame`
in the module block of `Lib.antt` before declarations. Run the pinned
`antt report --no-cache src/ObservedFrame.antt` in `roundoff`. Check
the source digest, exit status, accepted verdict, holes, assumptions
and extensions. The first two attempts without a recognized module
declaration stopped at NoModule. Both failures are retained.

Controlled receipts UDR-20261221-FRAME01 through FRAME04 cover the
build and response comparisons, native mutations and archive readback,
first-call observation and closed proofs, and the composition audit,
respectively. The raw structures, observations and manifests stay in
controlled storage.
