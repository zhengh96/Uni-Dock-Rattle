# Gaussian floating-point operator proof

Run from the repository root with the pinned toolchain in `../toolchain`.

```sh
mkdir -p build
ANTT=../toolchain/rattle/build/cargo/release/antt \
    python3 tests/gaussian_operators/check.py > build/gaussian-operators.json
```

The script stages the crate's proof files verbatim in a temporary AnTT
project. It imports the Gaussian specification and the pinned Rattle
libraries, disables the cache and checks every dependency. The compiler
prelude and typing library require the native extensions `nat`, `char`
and `string`. This test has a different trust boundary from the standalone
real error audit.

For plain binary64 operands the Rust dialect evaluates a product by rounding
each operand to binary64, multiplying, then choosing the result bits.
`Rattle.core.specs.Numbers.F64.Operators.IsProduct` therefore equates the
canonical result to the product of the **rounded** operands. The Gaussian
specification multiplies the original operands. The same distinction occurs
for addition and subtraction.

`RattleSep.Proofs.Floats.rounded_same` identifies each rounded operand with
its canonical form using the first field of
`RattleTyping.Scalars.InRange (floats (plain binary64))`. This is a type
fact even for infinities, subnormals, signed zeros and NaNs. Registering
the lemma alongside `auto` lets `grind` discharge the eight Gaussian
postconditions from a record of the operator and exponential contracts.

The file also checks two counterexamples. Without the binary64 range fact,
rounding 2⁻¹⁰⁷⁵ before multiplication by two yields zero, while rounding
the product yields 2⁻¹⁰⁷⁴. For NaNs, a legal choice of sign and payload can
differ from the arithmetic operation's canonical NaN.

`Trace` is a hand-written model of the facts for the straight-line kernel.
This test checks the tactic against those facts. Certification of the
actual generated goals, compiled program and executable still requires
the Rattle build and its native verdict.
