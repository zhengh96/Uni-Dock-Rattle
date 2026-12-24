# RINGWRITE01 • Cartesian alignment gradient

Open engineering regression on 141340b8. Use the same stored center, tangent,
chord and incoming field. At vertex j, chord is the previous point minus
the next, including closure. For each cyclic permutation (i,b,c) of (0,1,2)
the real destination is old[i] + shared[i] + tangent[b] chord[c] −
tangent[c] chord[b]. Round both products, their difference, the addition
to shared and finally the addition to old separately to binary64, ties
to even. Require the old operation order and all component words, including
signed zeros. Test lost prior, reversed sign, dropped center and reassociation.
Require a direct contract refusal at the corresponding clause for each
of the first three implementation faults.

Check the existing alignment path with an asymmetric ring and a nonzero
center offset. Exercise five and six vertices, repeated use of a destination
across rings, reversed order and the inactive area guard in separate
geometric tests. Reversal is a real symmetry. Compare each order to its own
reference. Use a separate production DOCK3 run with alignment enabled and a
disabled control, retaining input, build identity, outputs and failures.
For identical requests compare pre-change and new output bytes. A change
requires investigation before adoption. No inference on natural frequency,
runtime fractions or accuracy from these synthetic checks. Record the
diagnostic, scalar contract and production observations separately.
