# BFGSRESET01 · unprojected inverse BFGS after loss of positivity

Verified Rattle CPU time share is unmeasured. All four scripts in the
[frozen plan](bfgs-reset-plan.md) matched the retained native diagnostic,
including all 22 binary64 visit words, terminal replies and exit statuses.
Two trials distinguish a unit descent fallback from retaining the old
inverse. A third zero-entry example cannot distinguish them.

## How the operands become reachable

The [unchanged driver](../bench/line_trial.rt) calls
[Workspace::minimize](../physics/src/minimize.rs) with one coordinate,
zero tolerance and no step bound. It scripts only the evaluator replies.
The workspace chooses the points and calls the production
[Armijo and inverse-entry functions](../physics/src/lib.rt). The
historical image is the one recorded in [LINETRIAL01](line-trial-native.md).
The original wrapper failure and the successful repeat with identical
program bytes remain part of that record. No new build was performed.

Take b = 2⁻⁸⁰, z = b/2 and s = 2⁻⁴⁵. Starting at b with gradient b sends
the first trial to zero. The stored gradient change rounds to −1, so
the initial scaling and update leave the inverse at b. The new gradient
−1 sends the next trial back to b. Returning the same original value
and gradient rejects that trial. The half step reaches z. The gradient
there is −2³⁵, so curvature is negative and the update is skipped. Thus
the next accepted point is z + s. All accepted and rejected points pass
the negative predicted-slope test. The only energy rejection is the
revisit. The positive curvature products exceed the relative guard by
many orders of magnitude, with all squared norms finite and nonzero
before the final callback.

For the next gradient G = 2⁹⁰, the stored y = RN(G + 2³⁵) equals 2⁹⁰.
This reaches the BF01 operands with positive curvature 2⁴⁵, prior
inverse b, Hy = 1024 and ρ = 2⁻⁴⁵. The scalar exact inverse secant s/y
is 2⁻¹³⁵. But RN(1 + 2⁵⁵) = 2⁵⁵, so the rounded factor is 1024. The
entry computed even exactly on those rounded arguments is zero.

There is a separate loss at y = 2⁸⁷. Here the factor still carries the
unit addend. The exact entry on that factor is 2⁻¹³². The left sum
2⁻⁷⁹ + 2⁻¹³² is halfway between binary64 numbers, rounds to 2⁻⁷⁹
and cancels the right term. At y = 2⁸⁶ the increment is a whole spacing,
so the entry remains positive.

## Observations and counterfactuals

The table compares the last native visit with the real scalar secant
applied to the same stored inputs and the rounded trial if a zero write
were suppressed. The former uses stored y, including its prior rounding.
The main scripts accepted four steps in six evaluations. The unit case
accepted three in four. Each finished with zero value and norm, gradient
stop, exit 0 and empty stderr.

| Case | Predicted entry | Native last visit | Real secant trial | Suppress zero write |
| --- | ---: | ---: | ---: | ---: |
| factor | 0 | −2⁹⁰ | z | −1024 |
| entry | 0 | −(2⁸⁷ − 2³⁵) | z + 2⁻⁹⁷ | −128 + 2⁻⁴⁴ |
| positive | 2⁻¹³¹ | z + 2⁻⁹⁶ | z + 2⁻⁹⁶ | z + 2⁻⁹⁶ |
| unit | 0 | −2 | 0 | −2 |

The [arithmetic replay](../bench/bfgs_reset.py) predicts the zero entry
and nonpositive descent using binary64 operation order. The next visit
agrees with subtracting G directly. The native protocol does not reveal
the matrix or a reset flag. Other implementations producing the same
visits remain observationally equivalent.

The [development tests](../tests/test_bfgs_reset.py) compiled disposable
Rust variants. Suppressing a zero write produced exactly the last column.
Changing the descent test from `<= 0` to `< 0` left the final reply
unused in all three zero cases, giving driver exit 2 and no stdout.
Both variants matched the positive control. No altered solver was used
for the native observation. Scripted replies following a divergence
have no interpretation as an alternate trajectory. These synthetic
scales do not estimate molecular incidence, convergence or accuracy.
No new machine proof of the workspace or its matrix writes is claimed.

## Reproduction

Use the Linux image recorded in the plan as a regular file in `PROBE`
and a fresh path on an executable filesystem for `OUT`. The source
comparison requires both commits locally.

```sh
git diff --exit-code 8fdfb34f 399fed92 -- kernel gaussian physics enum_probe bench/line_trial.rt
python3 -B -m scripts.research skills
python3 -B -m pytest -q -p no:cacheprovider tests/test_bfgs_reset.py tests/test_line_trial.py tests/test_line_ledger.py tests/test_bfgs_step.py
python3 -B -m bench.bfgs_reset capture "$PROBE" "$OUT"
python3 -B -m bench.bfgs_reset verify "$OUT" 4d5fb22833cfa2d63df6ef58f78335842aab14383c401db4c91733009994dfc3
```

The frozen tests at `4a197c54` failed eight times on the absent observer.
At `4ce4d19f` all eight focused tests and all 60 tests across the four
suites passed on one Linux CPU with Python 3.12.2 and Rust 1.99.0-nightly
(d453bdd8f). We checked the saved requests, stdout, stderr and statuses
again against the independent hand fixtures. The factor stdout SHA-256 is
`f2d53c09c2bd8dc1fad034e962da5689e903373ac0a3143b6599844936351f21`.
Matching the receipt verifies the recorded bytes. Its digest alone cannot
prove execution or compiler provenance.
