# FARZERO01 · Signed zeros on the hydrophobic tail

Verified Rattle CPU time share is unmeasured. This focused AnTT result
addresses the two accumulators in the disclosed FARFLAGS01 experiment.
It changes no execution path and leaves the complete contact contract
in force.

## What holds for every finite binary64 accumulator

[FarZero.identity](../roundoff/src/FarZero.antt) proves
`add binary64 x (−0) ≡ x` for every `Good x`. Here `Good` means finite
and representable in the library's normalized binary64 format. This
includes both zero signs, every subnormal and the largest finite numbers.
The library also permits constructing unnormalized finite values, so
finiteness alone on its abstract `Float` type would be insufficient.

The proof first reduces the exact signed numerator in the IEEE sum.
For positive x the opposite-sign sum with −0 has x's positive sign,
including at +0. For negative x the two signs agree, including at −0.
The resulting fraction represents exactly the original significand
and exponent. The library's `RattleFloats.Proofs.Shapes.round_snaps`
therefore returns the same word in round-to-nearest ties-to-even.
No magnitude bound, normal-only assumption or approximate error
estimate enters this equality.

## Six outputs of an active contact

Let d be the finite stored gap in Å, with d ≥ 1.5. Let h be a finite
strictly negative binary64 hydrophobic weight, with the aromatic
weight fixed to **+0** and either aromatic flag. For arbitrary finite
binary64 incoming energy e and radial accumulator s,
[tail](../roundoff/src/FarZero.antt) takes the six postconditions of
[Hydrophobic.Contract](../roundoff/src/Hydrophobic.antt), as specified
for [add_hydrophobic](../physics/src/lib.rt). It proves each of the
following word equalities.

| Slot | Active | Inactive |
| --- | --- | --- |
| Ramp value | +0 | +0 |
| Ramp slope | +0 | +0 |
| Hydrophobic component | −0 | +0 |
| Aromatic component | +0 | +0 |
| Energy | e | e |
| Radial accumulator | s | s |

The first ramp comparison must be false by transitivity of finite
values. The second is true, including at the knot. The two active
products are −0 because RN(h + (+0)) equals h and h is strictly
negative. Applying `identity` separately preserves e and s.
`PairResult.same_finite` transfers each finite
[Physics.same](../physics/specs/Lib.antt) postcondition to exact word
equality. The inactive column follows the caller's explicit tuple.

The `omitted` theorem shows that the inactive postcondition for slot 2
contradicts this active contract, using the sign bit. `witness` supplies
all six clauses at d = 1.5, h = −1, e = −0 and s = +0. This example
also distinguishes interchanging e and s. Thus skipping the classification
and returning the inactive tuple would violate the existing interface
even when both accumulators agree exactly.

## Sharp controls

* `below` uses the predecessor of 1.5. With weight −1 and incoming
  +0, the energy is −2⁻⁵² and the radial accumulator is +1.
* `nonnegative` uses an incoming −0 and a zero ramp. At weights −0,
  +0 and +1, adding the computed +0 changes the accumulator to +0.
  This also refutes replacing −0 by +0 in `identity`.

These are supplied arithmetic operands. No claim about reaching them
in a particular docking trajectory follows. The proof does not verify
classification, the stored gap computation, the angle or hydrogen-bond
gates, complete contact assembly, or the executing host. It gives no
speed, scientific-quality or data-set frequency estimate.

## Focused checks

At engine base `4dd4e122`, with the pinned release AnTT checker in
`ANTT`, run from a disposable Linux checkout.

```sh
python3 -B -m scripts.research skills
python3 -B -m pytest -q tests/test_far_zero.py tests/test_proof_sites.py \
  tests/test_proof_diagnostics.py tests/test_skill_discovery.py
(cd roundoff && "$ANTT" report --no-cache --no-advice src/FarZero.antt > far-zero.json)
```

For each `DockRoundoff.FarZero.*` entry in
[proof_audit.py](../scripts/proof_audit.py), replace the unique
expression in a fresh copy and rerun the report. Require exit 1,
`rejected:user`, and a direct rejection of the named declaration
without an unadmitted dependency. A broken proof alone does not
establish falsity. The signed-zero and predecessor controls above
distinguish the changed claims.

The initial scalar controls passed while registration failed on the
absent module. The original final Linux check, which also included the private skill-integrity tests, passed 29 tests. The uncached AnTT
file report accepted 13 declarations and checked 207 imported modules,
with the pinned `nat` extension, no holes and no assumed declarations.
Replacing the second operand of `identity` by +0 produced a direct
`RewriteNoOccurrence`. The other six controls produced direct
`TypeMismatch` errors. These include replacing either accumulator
by the other, claiming a contradiction with an active receipt,
losing the sign of the hydrophobic component, ignoring the adjacent
slope and preserving a negative zero with a nonnegative weight.
The original arithmetic observation is recorded at `1cb41611`.
The checks here use only its disclosed synthetic boundary conditions.
Full-project and native verification remain separate.
