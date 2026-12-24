# RR-12 · Grid ticks after large translations

For finite stored binary64 coordinates $a,o$ in Å, define the exact local
offset in ticks as $x=(a-o)10^6$. One tick is $10^{-6}$ Å. Let $d$, $u$
and $z$ be the rounded difference, scaled difference and shifted value
returned or used by [the grid kernels](../physics/src/lib.rt).

$$
d=\operatorname{fl}(a-o),\qquad
u=\operatorname{fl}(10^6 d),\qquad
z=\operatorname{fl}(u+1/2).
$$

[`CartesianGridGuard.from_source`](../roundoff/src/CartesianGridGuard.antt)
takes the two [extracted contracts](../roundoff/src/GradientNative.antt)
`N.shifted_tick a o s`, `N.grid_index s.0 s.1 i`, finiteness of the two
inputs and a successful guard `i.0 ≡ true`. It proves both returned words
equal the corresponding IEEE operations and the returned index equals the
unsigned cast of the shifted word. For $t=i.1$ it gives

$$
t\le z<t+1,\qquad |t-x|\le 0.501.
$$

The earlier [absolute-coordinate version](../roundoff/src/Distance.antt)
remains available. The guard imposes no absolute bound on either endpoint.
For example $o=2^{60}$ and $a=o+256$ give exactly 256,000,000 ticks.

## Derivation

1. Both IEEE comparisons imply that the returned scale is finite and
   $0\le u\le 2^{32}-1$. This recovers the scaled expression from
   `same` and rules out NaN or infinity in $d$ because multiplying such a
   value by the positive finite million cannot give a finite result.
2. `backwards` uses `fl_error_of_result`, including the subnormal absolute
   term, to obtain $|u-10^6d|\le2^{-21}$ ticks and $|d|\le4295$ Å.
   Using the same rounding lemma on the subtraction gives
   $|d-(a-o)|\le2^{-40}$ Å.
3. `shift` bounds the addition error by $2^{-21}$ ticks and proves
   $0\le z<2^{32}$. Thus the [trait cast](../roundoff/src/CartesianGridCast.antt)
   truncates without clamping. `conversion` combines the three errors to
   bound $|z-(x+1/2)|$ by $2^{-19}$ ticks. Adding one half tick suffices.

## Reproduction and adverse cases

The roundoff project registers both modules. Use the pinned checker
and the native enumeration probe from the matching engine sources.

```sh
python3 -m pytest -q tests/test_grid_guard_*.py
(cd roundoff && "$ANTT" report --no-cache src/CartesianGridCover.antt)
python3 -m bench.cartesian_enumeration "$ENUM_PROBE" --grid-guards
scripts/ci.sh proofs
```

The tests use exact rational values of stored inputs. Two concrete witnesses
are also checked inside the proof itself, `rounded_half` and `translated`.
Each alteration below should cause a direct failure at the stated declaration
when applied on its own. Unspecified origins are zero.

| Declaration | Alteration | Witness |
| --- | --- | --- |
| `guarded` | Reduce the admitted upper endpoint by one | $u=2^{32}-1$ |
| `backwards` | Require $\lvert d\rvert\le4294$ | $d=4294.5$, $u=4294500000$ |
| `shift` | Require $z<2^{32}-1$ | $a=18014398505/2^{22}$ |
| `conversion` | Tighten the upper error to $2^{-80}$ | $a=4722366482869645/2^{73}$ |
| `quantization_error` | Require $t-x\le0.5$ | Same $a$ rounds to scale $0.5$ although $x<0.5$ |
| `quantization_error` | Require $x-t\le0.499$ | $a=1/128-2^{-35}$ gives $t=7812$ |
| `from_source` | Use the rejected branch | $a=8192$ produces a saturated index outside the truncation relation |
| `from_source` | Cast $u$ | $a=1/128$ gives $7812$ instead of $7813$ |
| `rounded_half` | Reverse the strict comparison | Stored binary64 value of `5e-7` |
| `translated` | Add one to the expected tick | $a=2^{60}+256$, $o=2^{60}$ |

## From six returned readings to a single insertion

[CartesianGridCover.contact_push](../roundoff/src/CartesianGridCover.antt)
consumes two triples of successful native calls, one for each atom.
It requires finite stored coordinates, the same stored origin on each
axis, an in-shape query cell, and exact squared separation of the stored
points strictly below 64 Å². For any initial bucket and one occurrence
of the receptor, the modeled build appends exactly its original index
once, preserving the prefix.

The proof reuses the [axis lemma](../roundoff/src/CartesianGridAxis.antt).
A missed window would force at least 8 Å on one axis. The three squared
distance lower bounds exclude raster rejection. The resulting window
and raster predicates imply the [unique push](../roundoff/src/CartesianGridPush.antt).
The earlier bounded-coordinate entry remains available with its original
hypotheses and negative controls.

The theorem has no absolute coordinate limit. Its scope ends at this
bucket transition. It leaves the input mask, uniqueness of receptor
occurrences, allocation and fallback, array accesses and the origin of
the live call receipts to the caller. A failed guard may involve
overflow. Distance, cutoff and energy proofs retain their own domains.
No speed or verified CPU share is inferred.

## Independent nonblind checks

The native diagnostic `1072746a97f52f263354d5445447c8542b2f6ca5dc82436c45acf6deb0cb0a8e`
reused the 3f51790 engine sources. Both synthetic queries took the grid
path and returned one external pair with the same energy and gradient
words as the full scan. The first pocket is centred at 20,000 Å on all
axes. For the second, exact rational arithmetic gives
$64-d^2=170749177790393319/2^{96}$ Å².

The distances to the query cell on the second example are
(8,000,001, 3, 2) ticks. Subtracting one tick on each axis would overstate
the first coordinate lower bound. On this example that change alone
still passes the production raster. With $R=8{,}000{,}000$ the modified
squared sum equals $R^2+5$, below $(R+1)^2$. It fails if the threshold
also changes to a strict $R^2+5$. This is an arithmetic counterexample
and a synthetic missing-contact trace. The production implementation
kept the pair. No modified executable was used for this control.

Eighteen new direct proof checks include the ten above, using a rejected
reading, reducing axis slack, widening the window premise, substituting
the query cell, changing the shared origin, replacing the requested
point, appending the ligand index and losing the prior bucket prefix.
Seventeen failed with TypeMismatch. The one-tick change reached
TacticRefused at `by_error`. The rational witness independently checks
why the smaller slack is unsafe. Eight existing omission and axis
controls were also rechecked. The targeted roundoff run admitted
2,053 declarations. This targeted run does not certify the full audit.

The restricted UDR-20261220-GRID-GUARD01 package retains the attempts,
source checks, raw requests, responses and diagnostics. Manifest SHA-256
`534992fae0d83d956d4dac057d74150adbed9a2b5caee68744482194af9e214a`.
The contribution of RR-12 was the proposed relative-domain argument and
the adversarial input. The AnTT proof and pinned program checks here
provide independent evidence.
