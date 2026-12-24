# Cartesian gradient writeback

Use the pinned toolchain and run

```sh
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt check --no-cache src/CartesianWriteRows.antt)
(cd roundoff && ../../toolchain/rattle/build/cargo/release/antt check --no-cache src/CartesianWriteExamples.antt)
python -m scripts.proof_audit
```

The audit includes 21 direct rejections for these modules.

## Statement

For a fixed list of complete ligand rows and active internal pairs,
`CartesianWriteRows.all_axes` projects the gradient after the supplied blocks onto
any original site and any Cartesian axis. It equals a left fold starting
at binary64 +0 over the site's own writes in their original order. The
three axes share the same hits and attachment decisions. Use `sequential`
with an arbitrary incoming field to reason about contiguous segments
when other terms intervene.

* `CartesianWrites.project` compares an evolving field with an independent
  fold after stable selection by address. `frame` and `untouched` preserve
  unrelated slots. `preserve` states that the final local contribution
  is added to the live destination, including prior attachments.
* `CartesianWriteback.read_update` consumes the extracted three clauses
  of `GradientNative.gradient_update`. The existing finite-result and
  error theorem upgrades normalized equality to a literal third-word
  equality, including signed zeros. `Calls` checks the actual old words
  at every step. Each executed update requires the existing
  `GradientUpdate.Domain` bounds on old (2^30), active radial (8193),
  angular (3) and direction derivative (2^24), all in absolute value.
  Its real local update error is at most 2^-22 + 2^-28 relative to the
  supplied inputs. This bound excludes upstream derivative error.
* `walk_correct` separates the ligand's local accumulator from global
  attached-site writes. An attachment with either zero sign makes no
  global call. A ligand still executes its radial step. `writeback`
  preserves all earlier writes on every slot. `pair_correct` describes
  distinct endpoints, and `CartesianWrites.aliased` keeps sequential
  addition and subtraction for a coincident destination.
* The row expansion places the local write after all attached writes.
  The next block receives this exact field. The pair block consumes the
  supplied internal gradient's projected axes directly. No distinctness
  or cancellation assumption is used by the sequence theorem.

## Concrete rejection cases

An earlier donor changes a destination from 1 to 2. Adding the next
row's wall of 1 with no active neighbors gives 3. An assignment would
give 1. For a repeated destination initially equal to 1, the increments
2^-53 and −1 produce +0 in order and 2^-53 in reverse. At equal internal
indices, adding 2^-53 to 1 and subtracting it leaves 1 − 2^-53.
The examples also distinguish a skipped angular −0 from a final +0
addition and check both sets of three projected axis slots.

## Remaining host obligations

The theorem projects a supplied sequence. An internal block directly
uses its supplied projection. Its validity condition is trivial because
that block makes no call to `gradient_update`.

Connecting the model to
`physics/src/objective.rs` still requires deriving the hit list from
the actual traversal, identifying each search/internal result with
its native postconditions, verifying direction derivatives and optional
attachment identity, and proving array validity. Host `geometry::add`
and `geometry::sub` are modeled as the corresponding IEEE operations.
Their compilation and all accumulated magnitude bounds remain separate
obligations. The per-call theorem does not bound the total real error of
arbitrarily many updates or prove global finiteness. Wall gradients are
inputs. The optional inner wall lies between the external and internal
loops and needs its own transition. Bias, ring, strain and subsequent
coordinate transformations remain outside this model.
