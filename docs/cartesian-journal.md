# One journal for pair energy and gradient updates

Run `bash scripts/ci.sh proofs` to check the four journal modules and their
mutations. The objects below are typed witnesses of call contracts. Their
physical origin and the link to a particular execution remain external.

## External path

1. `CartesianJournal.joint_batch` extracts the ordered original key and
   native search tuple from each taken branch. A missed candidate emits
   neither a hit nor an energy term. A pruned candidate has no journal
   entry. `Supplement` contains no search result.
2. `CartesianJoint.blocks` derives one gradient block per enabled ligand
   row, including empty neighborhoods. Its `B.Hit` entries consume the
   output in the supplied journal. `layout` constructs the layout proof and
   `unique` excludes another layout for fixed logs, walls and supplements.
   `CartesianReceipts.ledger` checks every raw tuple against the complete
   hit, including the auxiliary fields at the original ordered pair key.
3. `CartesianJoint.joint` takes the existing `R.Valid` for the row logs
   and `Ready` on the generated blocks. These latter premises are the
   per-axis numeric domains, signed-zero guard and update contracts at
   the evolving local and global values. No comparison with the final
   gradient or caller-selected hit list is a premise. The conclusions
   include strict reference order and uniqueness, both directions of
   pair membership, the hit count, full result sequence, equality of the
   energy words to the pair events' active terms, and the sitewise
   projection of `W.all_axes` from a cleared gradient.

The ledger has no numerical premises. Use it with the same input tuple as
`joint`. Two logged answers with the same energy but different projected
axes must stay distinguishable. The `receipt` mutation interchanging the
x and y outputs leaves both the energy and the pair index unchanged.
Deleting an empty ligand row would also preserve the flattened hit list
but lose its wall write. The row layout rejects that transformation.

## Internal path

`CartesianInternalJournal.internal` consumes the fixed ordered ligand
pair list and `T.Run` on its generated batch. `ligand_sites` checks the
original indices, radii and all six coordinate words of the two ligand
entries. The three coordinate-swap controls keep the exact squared
distance unchanged. For example, swapping x values 1 and 3 reverses
the signed displacement and therefore the nonzero x projection.
`CartesianReceipts.internal_receipts` binds each branch to the original
full output. The active list and pair energy words agree with
`T.expected` and `E.terms`. Each active pair expands to one plus and one
minus using its returned axis, without a separate update receipt.
The gradient argument is arbitrary so the optional inner-wall step can
be accounted for between the two loops.

## Host obligations

The host must supply the original masks, site accessors, weights,
flags, direction weights, grid choices and exclusion certificates.
Per enabled row it also supplies the incoming energy and wall gradient.
Each hit still needs the ligand direction derivative, three update
receipts and the optional attachment data (index, derivative and any
executed update receipts). These are addressed by the ordered pair,
which occurs at most once in the external reference. The data must
correspond to the physical trajectory. In particular, whether a
direction has an attachment still needs a host proof.

The internal pair list, exclusions, flag lookup and scaling factor are
inputs. The internal proof preserves the supplied order and multiplicity.
It does not establish the pair list's topological correctness. Binding
both source loops, native array accesses and extra terms, threading row
energy through walls, and bounding the full gradient's accumulated real
error remain separate obligations.

Two examples separate these obligations. When there are two enabled
ligand sites and no receptors, each row may enter with a different
energy under `R.Valid`. A missing attachment can likewise satisfy
`Ready` if the missing side is specified as absent. The theorems here
alone cannot establish the total energy or a direction choice.
