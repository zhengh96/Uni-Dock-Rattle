# Hydrophobic and aromatic contacts

For a selected hydrophobic pair, the input d is the supplied binary64
surface separation in Å. Define V = clamp(1.5 − d, 0, 1) and G = −1
for 0.5 < d < 1.5, zero elsewhere. At each kink G is the constant-side
slope. With weight h and gated aromatic weight b = a if aromatic and
zero otherwise, the six real targets are

    V, G, h V, b V, e + (h + b) V, s + (h + b) G.

The last two start from the represented energy e and radial derivative s.
The implementation rounds the combined weight before multiplying and keeps
separate components for reporting. The disabled aromatic component is +0.

For canonical finite inputs satisfying |d| ≤ 6, |h|, |a| ≤ 1, |e| ≤ 64
and |s| ≤ 256, `roundoff/src/Hydrophobic.antt` proves
`hydrophobic_return` conditional on the six return clauses. All results
are finite and agree with the specified operations. Absolute errors
are bounded by 2⁻⁴² for V and G, 2⁻⁴¹ for the components and 2⁻⁴⁰ for
the totals. This excludes coordinate rounding, selection of contacts,
and errors already present in e and s. The knot convention does not
define a two-sided derivative there.

Run `scripts/ci.sh proofs` for the mathematical check. Run
`scripts/ci.sh development` for bitwise order and independent rational
checks in `bench/check_hydrophobic.py`. The 47a1306 development build
passed 2,228 cases and rejected 23 invalid inputs. Its three fixed
Astex requests (1G9V, 1S19, 2BSM) produced byte-identical responses to
the earlier development control. These checks cannot establish scientific
noninferiority or native verification. The native gate is
`scripts/ci.sh rattle`, including mutations of the upper knot, aromatic
component, combined weight and radial slope.
