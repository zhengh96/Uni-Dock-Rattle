# UDR-TAILHOST01 · Cartesian energy after the internal pairs

Verified Rattle CPU share is **unmeasured**. This exposed synthetic regression
tests the host sequence assumed by [Cartesian stitching](cartesian-stitch.md).
[Ring overlap](ring-overlap.md) tests field history. The added question is
whether the host actually adds each return, even when the final energy
cannot distinguish a missing call.

## Plan before execution

Run the real RD3 reader and Search::cartesian on the development export
only. Use a planar six-site polygon with center zero and vertical unit
normal. Two sites exceed the upper y face by 1/2 Å. Their wall energies
sum to 10 kcal/mol. Require empty candidate and internal pair lists.
Supply ring rows even outside Alignment. Compare all terminal words with
an untouched export and all recorded tail events with a separate model.
Require strict order, argument and result words, including signed zeros.

- Disabled bias must return +0 and the host must add it. Exercise both
  negative and positive zero weights, along with a positive weight on
  an empty penalty list. Exercise an active Gaussian anchor at zero distance.
- Unit-scale Alignment at distance one gives a heavy-site anchor contribution
  of 5 using stored strength 1/3. The two parallel rings return −15 and
  −2⁻⁵⁰. A perpendicular ring between them returns −0. Inserting the small
  term first rounds the tie at 15 back to 15. Inverting the order preserves
  the small term. A planar kind-1 row at angle zero returns its share 2,
  weighted by 1/2. Expect 1 and 1 − 2⁻⁵⁰ respectively.
- At prior −1, weight 1 − 2⁻²⁷ and subtotal 1 + 2⁻²⁷, require separate
  product rounding to 1 and final addition to +0. Fusing gives −2⁻⁵⁴.

Run compiled interventions on isolated copies. Omit the disabled bias call,
elide the outer addition of a zero bias, reverse the ring loop, skip enabled
strain with no penalties and fuse the finish operation. Require each build
to complete and be rejected on the intended case. Preserve the printed
events even when terminal words agree. Stop on an unexpected mismatch.
The experiment uses no docking data, blind cases or performance timing.

## Extension after the first six cases

All six controls and five faults passed their planned checks. The initial
design leaves a positive-only guard indistinguishable from a nonzero
guard. Before testing that change, add one exposed Gaussian case with
the smallest negative subnormal weight and share 1/2. Expect both strain
calls, a weighted term of −0 and total 11. Compile the positive-only guard
and require an event change confined to this case with no terminal change.
This weight is set directly on Search. No production reachability is assumed.

## Results

On Linux x86-64, Python 3.12.2 and rustc 1.99.0-nightly (`d453bdd8f`),
the seven requests passed the event and terminal checks on the
`24168cfc` host. The tests and standalone driver each build an untouched development
control, one observed copy and six observed interventions. The two
build sets gave identical request and stdout bytes. All 14 tests passed.
The original missing-module failure, three malformed prefixes accepted
by an early reader and the missing extension case are preserved in the
internal UDR-TAILHOST01 working record.

| Intervention | Cases with changed events | Changed final energy |
|---|---|---|
| Omit disabled bias and its addition | off, empty | None |
| Call bias but omit zero addition | off, empty | None |
| Omit enabled strain for zero penalties | empty | None |
| Require positive strain weight | subnormal | None |
| Reverse the ring loop | small_first, large_first, rounded | First two exchange 1 and 1 − 2⁻⁵⁰ |
| Fuse multiply and add | rounded | +0 becomes −2⁻⁵⁴ |

The observed copy renames callees and logs the actual calls. Both Search
methods are unchanged. The event comparison begins at bias entry. It
includes nested anchor and strain subtotal additions, every subsequent
outer addition, ring strengths and scale, strain weight and row count,
finish arguments and both returned words, and the actual terminal word.
The independent Python reference rounds exact rational sums and products
to binary64 with ties to even. At the fixed parallel geometry multiplying
by 30 then halving is equivalent to multiplying by 15, with all nonzero
ring terms normal. The perpendicular ring explicitly preserves −0. The
first outer prior is checked against 10. Earlier coordinate and wall
additions are kept in stdout but their histories are outside the check.

This assesses these synthetic scalar histories only. It trusts the
diagnostic wrappers, input parser, compiler, Python rounding and ordinary
gradual underflow. Only finiteness is required of the gradient. Internal
and external pair loops are empty. No native Rattle build, proof,
end-to-end docking quality or timing claim follows.

### Reproduce on a development host

Run from the checkout root with a fresh output directory named
`capture`. The driver uses the Rust 2024 edition and the existing
development dialect renderer. It retains isolated sources, binaries,
requests, build logs, stdout, stderr and process exit codes.

```sh
python3 -B -m pytest -q tests/test_tail_host.py
python3 -B -S -m bench.tail_host capture
export LC_ALL=C
sha256sum capture/request capture/*/stdout | sha256sum
```

| Record | SHA-256 |
|---|---|
| Initial plan at `02538da0` | `642d43a58108f877f02517c87ff542c0e8d90b42638c12e80c4fe49be20530c0` |
| Extended plan at `701b0fc0` | `d4de756b5111d361aa70ddd30ec41f129c7315671ff7c53368d17d7d6e3f66eb` |
| Seven requests | `56c96e05ca89dbf5884efacbd3bd1f186423533bce7920f0aaef5b800847a75f` |
| Healthy trace stdout | `b69664c088e6372c57f3be594f693b3002fc0cac5bc3173b20ab273905de8f01` |
| Request and eight stdout digest lines | `09c4171b5949da1925b4203742458aa169885fe9e6f2ab2290143775fdf95490` |
