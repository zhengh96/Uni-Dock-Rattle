# Binding the Vina pair to the real error bounds

The checked endpoint is [`pair_base_error`](../roundoff/src/PairBinding.antt).
Its only premises are the input domain and the eleven postconditions of
[`pair_base`](../physics/src/lib.rt). Write the nested returned tuple as
`(g, r)`. All eleven fields are finite for represented binary64 inputs with
|d| ≤ 6 Å and |a|, |b|, |w| ≤ 1.

Let p = a exp(−4d²), q = b exp(−(d−3)²/4), z = min(d, 0),
u = p + q and v = −8dp − (d−3)q/2 in real arithmetic. The theorem bounds
absolute errors in kcal/mol for energies and kcal/(mol Å) for radial slopes.
It also includes the two-sided derivative of the overlap penalty at contact.

| Returned field | Reference | Bound |
| --- | --- | --- |
| g.6 | u | 2⁻³⁹ |
| g.7 | v | 2⁻³⁵ |
| r.0 | wz² | 2⁻⁴² |
| r.1 | g.6 + wz² | 2⁻⁴¹ |
| r.2 | g.7 + 2wz | 2⁻³⁹ |
| r.1 | u + wz² | 2⁻³⁹ + 2⁻⁴¹ |
| r.2 | v + 2wz | 2⁻³⁵ + 2⁻³⁹ |

## Source and proof

1. [The extractor](../scripts/pair_binding.py) accepts the current typed
   signature, two straight-line calls and ordered return `(g, base)`.
   It copies each named postcondition in order and uses the actual argument
   identifiers and Gaussian field indices of both calls. It rejects changes
   outside this restricted grammar. The source test requires exact agreement
   with [the generated module](../roundoff/src/PairNative.antt).
2. AnTT checks `from_calls` using the two callees' mathematical contracts
   with those extracted arguments. This establishes consistency with the
   eleven postconditions. The reverse implication `contracts` independently
   requires Gaussian weights a and b, overlap weight w, and inputs g.6 and g.7.
3. The edited source and the mathematical statement can change independently.
   The handwritten endpoint applies [the composition theorem](../roundoff/src/RepulsionPair.antt)
   and rechecks the seven bounds against explicit real formulas. It derives
   the intermediate energy and slope limits internally.

The extractor is a build-time source check. AnTT verifies the resulting
mathematical implications. A native Rattle verdict for the same source is
still needed to establish the executable's postconditions. This scope starts
at represented surface separation and ends before subsequent switches,
capping and accumulation across contacts.

## Reproduction

Use the pinned Rattle checkout beside this repository as `../toolchain`.
Run from the repository root with Python 3.12 and the project's AnTT binary.
The last command requires a fresh output directory.

```sh
python3 -m pytest -q tests/test_pair_binding.py tests/test_proof_sites.py
python3 scripts/pair_binding.py | diff -u roundoff/src/PairNative.antt -
ANTT=../toolchain/rattle/build/cargo/release/antt python3 -m scripts.audit_pair_binding build/pair-binding
```

The audit writes `positive.json` and `negative.json` with caching disabled.
The sole native extension is natural arithmetic (`nat`). The negative
project checks for direct type errors in named declarations. Parse errors,
missing dependencies and skipped obligations cannot satisfy those checks.
One control deliberately changes both the call and all three corresponding
promises to use a in place of w. AnTT must accept this internally consistent
variant, then reject it when the independent `contracts` theorem demands w.
Other cases change the slot order, a Gaussian weight, an exponential witness,
the input domain or one of the two combined error budgets.
