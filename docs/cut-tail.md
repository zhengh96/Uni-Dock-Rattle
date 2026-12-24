# Error in the termination test for the trans height

Verified Rattle CPU time share is unmeasured. This is a real-arithmetic
result for the [factorial-scaled recurrence](cut-cos-law.md). It addresses
the proposed tiny positive branch at `f9fa287`. No change to the engine.

Write $z=2τ$, $q=(2k+2)(2k+1)$, $N=(2k)!$, $S=W+V>0$ and
$P=z^{2k+2}S$. On the local frame $W=S\sin^2δ$, $0≤δ,τ≤π/2$,
[height_factor](../roundoff/src/CutCosLaw.antt) proves

$$ F = 2S\sin(δ+τ)\sin(δ-τ). $$

The original strict comparison only needed the sign of $F$. Recovering
the energy height needs its magnitude close to cancellation. The two
successive alternating bounds put $NF$ between $R_k$ and $R_{k+1}/q$,
in either order. Their separation is $P/q$. The theorem `remainder`
proves $q|R_k-NF|≤P$ by eliminating the alternating sign. Consequently
`height_budget` proves for every nonnegative $M$ that

$$ MP<qR_k \quad\Longrightarrow\quad M|R_k-NF|≤R_k. $$

In particular choosing $M=2^{64}$ corresponds to shifting the threshold
by two radix positions. This measures the error relative to the
**computed exact polynomial**, before converting limbs to floating
point. It applies at the index that passes the guard, even if the sign
was known earlier. The proof does not assert that a qualifying index
exists within eight terms. It establishes no bound on floating decoding,
`sin(δ+τ)`, the subsequent quotient, inverse sine, gradient or final
weighted energy.

## Negative controls and verification

* With $W=1,V=3,z=1,k=1$ the residual is zero while the exact test
  is positive. A zero remainder bound is false.
* Taking $δ=τ=π/4$ gives a zero test. Replacing the difference angle
  with the sum in the second sine would give $2S$.
* Dropping $S$ in the omitted power admits $W=2^{100}$, $V=2W$,
  $z=1,k=1,M=2^{64}$. Even the third lower polynomial exceeds the
  proposed budget, as checked with [exact fractions](../tests/test_cut_tail.py).
* At $τ=0,W=1,V=0,δ=π/2,k=1,M=4$, the residual is 4 and the test
  is 2. Dropping $N$ would require $8≤4$.

Use the pinned toolchain. Run `python3 -m pytest -q tests/test_cut_tail.py`
and from `roundoff` run
`../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CutCosLaw.antt`.
All four changed declarations were rejected directly with TypeMismatch.
The natural number extension remains trusted.
