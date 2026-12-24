# Signed dihedral in the Cartesian objective

## UDR-JACOBIAN01

Use [the oriented frame](dihedral-frame.md) with $u=B-A$, $v=C-B$,
$w=D-C$, $a=u\times v$, $b=v\times w$. For $L=|v|>0$ and nonzero
normals consider the locally unwrapped angle

$$
\phi=\operatorname{atan2}((a\times b)\cdot v/L,a\cdot b).
$$

The change in azimuth of a projected ray $p$ about $n=v/L$ is
$(n\times p)\cdot dp/\|p\|^2$. For A subtract the rotation of the
first ray. For D add the rotation of the second. This gives

$$
J_A=-La/(a\cdot a),\qquad J_D=Lb/(b\cdot b).
$$

With the outer endpoints fixed, express $B-A$ and $D-C$ in parallel
and perpendicular components about $n$. The differential of $n$ is
$(I-nn^\top)(dC-dB)/L$. In the two azimuth differentials, rotation
of a common transverse basis cancels. The remaining change from the
axis is $K\cdot(dC-dB)$, where

$$
K=\frac{u\cdot v}{v\cdot v}J_A-\frac{w\cdot v}{v\cdot v}J_D.
\qquad J_B=-(J_A+K),\quad J_C=K-J_D.
$$

All four rows have units rad/Å. The displayed identities are a
mathematical derivation, subject to a consistent local angle branch.
The [OpenMM reference implementation](https://github.com/openmm/openmm/blob/master/platforms/reference/src/SimTKReference/ReferenceProperDihedralBond.cpp)
also uses two outer contributions and a shared axial correction.
Compare sign conventions before comparing force and angle gradient.
The development test differentiates an independent angle defined
by projecting A−B and D−C into the normal plane. It checks all
12 entries at two step sizes, including the order at the host boundary.

## Computed words and evidence

After the existing strict degeneracy test, the [host](../physics/src/torsion.rs)
passes two dot products, the three squared norms and both normals to
[dihedral_jacobian](../physics/src/lib.rt). The 20 postconditions
specify rounded length, four ratios, six endpoint gradients, three
corrections and six middle-site gradients. Division follows negation
for A. Keep both multiply operations before subtraction for K. B uses
minus one times the rounded sum. C subtracts the D component from K.
The kernel returns A,D,K,B,C in that order. The caller publishes A,B,C,D.

For d01471a the official compiler checked Physics and produced fresh
enum_probe and dock verdicts, reusing pinned dependencies. The test
export and this commit differ only in the refreshed pair-binding
receipt. The repeated no-cache pair-binding audit generated identical
bytes. An initial file audit incorrectly passed the directory-only
parallel flag. The corrected file invocation admitted 56 declarations
over 158 modules in GradientNative. The independent focused run passed
277 Python checks and both development angle tests after an initial
failure with the new kernel absent.

| Binary | SHA-256 |
| --- | --- |
| Compiler | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| enum_probe | `c4538b9cff0084bcdde5fb847ca65675fd1318a7e310478f8d570298b51aa0f0` |
| dock | `b8fa82ff8f21e3d8031cd3bf8702f7bcd7c7df1b10f88cc0297f1ed05d3d6ef9` |

Six complete responses matched prior controls byte for byte over
1G9V, 1S19 and 2BSM, default and inner requests. In 16 analytic strain
cases the maximum absolute difference divided by max(1, absolute
expected value) was 2.78e−17 over 208 numbers. The native frame and
shared-destination cases also passed. UDR-20261221-JACOBIAN01 retains
the initial failures, new arguments, compiler phases, outputs and
proof records. Reproduce independently with the pinned toolchain.

```bash
python3 -B scripts/gradient_binding.py --check
bash scripts/ci.sh development
bash scripts/ci.sh proofs
bash scripts/ci.sh rattle
python3 -B -m bench.strain_panel "$ENUM_PROBE"
```

The stage described here required 162 wrong implementations to fail
their designated checks. The current release requires all 174 defined in
`MUTANTS` of [scripts/native_pair.py](../scripts/native_pair.py). The
older 403b2a6 still requires exactly 153. The
new image has no time attribution or paired quality estimate. This
stage leaves the host wiring, the continuous derivative, upstream
conditioning, atan2 and the potential derivative as separate obligations.


## Conditional roundoff and translation

[JacobianBalance](../roundoff/src/JacobianBalance.antt) uses the
generated 20-clause result type and the final 15 postconditions.
Its reference is exact arithmetic **at the supplied binary64 values**
of the two endpoint multipliers, two axial ratios and six normal
components. All must satisfy the library's Good predicate. Each
multiplier must have magnitude at most 64, each ratio and each normal
component at most 16. The bounds use Å for the input coordinates.
The routine does not clip the operands to these limits.

| Quantity, per component | Absolute error bound (rad/Å) |
| --- | ---: |
| A or D | 2⁻⁴² |
| Shared correction K | 2⁻³⁵ |
| B or C | 2⁻³⁴ |
| Magnitude of the exact sum of the four returned words | 2⁻³² |

The last line follows by cancellation of the *same* reference
correction at both sites and an absolute error bound. It describes
the gradient in one common translation direction. It excludes
additional rounding in a later sum, multiplication by the potential
rate and scatter into existing gradients. The original 12-component
finite-difference fixture has two normals outside the proof domain.
The proof does not yet bound the first five words relative to the
exact coordinates or establish the derivative across the angle cut.

### Two checks at the native Cartesian entry

Take A=(0,h,−2⁻⁵³), B=(0,0,0), C=(0,0,1), D=(h/2,−h/2,1).
The signed angle is −3π/4. Choose the planar penalty with zero
tolerance and share binary64(π). Its derivative is two and the
search weight is one half. There is no other active interaction.
Writing t=1/h, the x derivatives in order are t, −t, −t+t·2⁻⁵³,
t. The B addition rounds a midpoint to even. A theorem requiring
an exactly zero total would therefore be false.

| h | Squared normals | Multiplier magnitudes | Measured exact sum |
| --- | --- | --- | --- |
| 1 | 1, 1/2 | 1, 2 | 2⁻⁵³ |
| 2⁻²⁴ | 2⁻⁴⁸, 2⁻⁴⁹ | 2⁴⁸, 2⁴⁹ | 2⁻²⁹ |

Both pass the runtime frame guard. The second case exceeds the stated
gain domain and the drift bound. It tests conditioning on synthetic
geometry. No frequency or quality claim follows. Both were run with
the enum_probe above using the [native driver](../bench/jacobian_balance.py).
Each x component is checked before summing its exact rational value.

```bash
python3 -B -m bench.jacobian_balance "$ENUM_PROBE"
python3 -B -m pytest -q tests/test_jacobian_balance.py
(cd roundoff && "$ANTT" report --no-cache src/JacobianBalance.antt)
```

The source at ed79b55 passed the uncached check with 218 modules,
15 local declarations and only the nat extension. Its receipt SHA-256
is `275259303ba8a0f8bf469beae6b32a4ac4ed82b3cb988da3c29b430f81f9d892`.
The two earlier attempts failed on missing list constructors and
the order of substitution in an intermediate finiteness proof.
Six changes each produced a direct TypeMismatch at the intended
declaration. They measure sensitivity of this proof. In particular,
failure to prove a tighter radius with the same proof does not
disprove that radius. See UDR-20261221-JACOBIAN01.
