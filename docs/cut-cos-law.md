# Classifying a local dihedral tolerance

Verified Rattle CPU time share is **unmeasured**. This is an exact real
arithmetic result for [UDR-R1, R2](research-protocol.md). Synthetic
controls use a known near-trans comparison problem. They provide no
blind evaluation or frequency estimate.

## Strict comparison and the boundary

In the [signed dihedral convention](dihedral-jacobian.md), the
offset δ from trans on the negative-x side belongs to [0, π/2]. The
polar coordinates x and y have units Å⁴. Let V = x², W = y². Angles
are in radians. [CutCosLaw.Frame](../roundoff/src/CutCosLaw.antt)
requires the interval for δ, W + V > 0 and W = (W + V) sin² δ.
The last equation is a geometric input to this result. A caller must
establish it for the actual coordinates and selected branch.

For τ in [0, π/2] define

$$
F=2W-(1-\cos(2\tau))(W+V)
 =2(W+V)(\sin\delta+\sin\tau)(\sin\delta-\sin\tau).
$$

`strict`, `inactive` and `boundary` prove respectively F > 0 iff δ > τ,
F ≤ 0 iff δ ≤ τ, and F = 0 iff δ = τ. The reverse strict implication
uses the sine Lipschitz bound to recover a positive angular gap.
`endpoints` constructs actual frames at δ = 0 and δ = π/2. Removing
the quadrant condition would admit δ = 5π/6 and τ = π/6, where F is
zero despite δ > τ. A zero polar radius also destroys the strict test.

## Finite polynomial certificates

Write z = 2τ and let Cₖ be the Maclaurin polynomial of cos through degree
2k, Sₖ that of sin through degree 2k + 1. The proof uses the library's
divided powers and proves Sₖ′ = Cₖ and Cₖ₊₁′ = −Sₖ. Starting with
1 ≥ cos z, monotonicity from zero gives first the signed sine error
and then the next signed cosine error. Thus `alternating` proves
(−1)ᵏ(Cₖ(z) − cos z) ≥ 0 for every z ≥ 0 and every k.

With R₀ = 2W, the recurrence for k ≥ 1 is

$$
R_k = (2k)(2k-1)R_{k-1}+(-1)^k z^{2k}(W+V).
$$

`scaled_test` proves that Rₖ is exactly (2k)! times F with Cₖ in place
of cos. `envelope` proves (−1)ᵏ(Rₖ − (2k)! F) ≥ 0. An odd Rₖ > 0
certifies δ > τ. An even Rₖ ≤ 0 certifies δ ≤ τ, including k = 0 if
W = 0. These implications in `decide` also hold when τ = 0.

**For τ > 0 an odd Rₖ = 0 also certifies δ > τ.** For odd k ≥ 1 set
p = (2k+4)(2k+3) and q = (2k+2)(2k+1). Then `two_steps` gives

$$
R_{k+2} = pq R_k + (p-z^2) z^{2k+2}(W+V).
$$

Since p ≥ 30, 0 < z ≤ π ≤ 4, and W + V > 0, the second term is strictly
positive. Consequently `improve` and `positive_tolerance` allow a
nonnegative odd bound to certify the strict result. The two extra
indices are used in the proof only. For W = 1, V = 3, τ = 1/2 the
first four scaled values are 2, 0, 4 and 116, and δ = π/6 exceeds τ.
At δ = τ = 0 all Rₖ are zero, so using this stronger rule without its
positive-tolerance hypothesis would be wrong.

## Scope and reproduction

The sign tests correspond to the proposed `angle::active` loop at
`9af70e2`. The proof covers arbitrary exact recurrence indices. It
does not establish that eight terms always suffice. If neither test
certifies a result, return an unresolved comparison. Decoding words,
the dyadic limb operations, overflow and carry bounds, the coordinate
and guard conditions and the actual call path remain separate obligations.

Run [the exact synthetic checks](../tests/test_cut_cos_law.py) using
the [pinned toolchain](../versions.env). The complete proof suite includes
ten direct rejections for this module.

```sh
python3 -m pytest -q tests/test_cut_cos_law.py
cd roundoff
../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CutCosLaw.antt
```

The configured native natural-number extension is trusted. Negative
controls target the strict direction, equality, endpoint values, Taylor
sign, factorial scale, parity of the terminating test, sign of the
two-step correction, and the strict positive-tolerance guard. A refusal
must occur in the changed declaration independently of other failures.
