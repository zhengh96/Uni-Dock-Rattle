# Reviewing Gaussian instruction samples

This procedure supplies the `inline` field of `cpu-samples-v1` for Linux x86-64.
With no approved instruction list every field stays null. Only the separate
`bench.coverage_samples` verification step can count verified instructions.
Use GNU readelf and objdump. The tests exercised binutils 2.38.

## What the Rattle compiler establishes

At Rattle revision `3237c1496bb7566637d2bacf51c67d8c984d4e56`,
`compiler/driver/src/bodies.rt` maps an explicit `#[inline(never)]` to
`Hint::NEVER`. The decision for a callee is consulted in
`compiler/backend/passes/quick-specialize/src/policy.rt` and
`compiler/backend/passes/optimize/src/heuristics/advisor.rt`. This leaves
the compiler free to inline other functions *into* the Gaussian body.
In particular, both exponentials and their helpers need separate provenance.
`compiler/backend/link/src/elf/symbols.rt` writes a function name, address
and size with separate suffixes for thunks and shortcuts. Such a symbol
does not supply an inline stack for each instruction.

The source pin covers the reviewed `gaussian/src/lib.rt` with SHA256
`47cfba34f9709917a71804914e6348c01c61bd5a72aa54a30cfcb3bb371fca7f`.
Changes to that source require a new audit and an explicit pin update.
The build and proof checks must independently bind the source to the actual
verdict ELF.

## Review steps

1. Retain the exact unstripped ELF, native capture, identity file and
   original records from `bench.sample_cpu`. Pin the identity file digest in
   a separate reviewed record. Require a complete replay with zero reported
   loss. Use the same representative workload, CPU affinity and thread count
   as the acceptance experiment.
2. Inspect the complete function with the commands below. Use the program
   headers to convert virtual addresses to file offsets. For an executable
   segment the offset equals `p_offset + address - p_vaddr`. Confirm the symbol
   is unique, the chosen code is reachable and the actual control flow
   enters instruction boundaries. Reject ambiguous alternate entry points.
3. Trace register and memory values back to the arguments and exponential
   results, then onward to the returned components, energy and derivative.
   Archive the annotated data flow with the review. If a direct operation
   cannot be distinguished from an inlined callee, omit it. Exclude all
   nested or shared work, calls, branches, helper functions, moves, spills,
   dispatch, padding, fused arithmetic and vector work.
4. In the existing `rattle-leaves-v1` file put one half-open file range
   per approved instruction. Each leaf carries the exact symbol
   `gaussian::gaussian_pair`, `inline=false`, and source, contracts and theorem
   references. Each range begins at the first byte and ends just after the
   instruction. Include the same set in the review below. Preserve both
   files byte for byte. Have an independent reviewer pin the SHA256 of the
   instruction review after inspecting the disassembly, proof and data flow.

```sh
readelf -Ws dock.verdict
readelf -Wl dock.verdict
objdump -dwz -M intel --disassemble='gaussian::gaussian_pair' dock.verdict
```

The following illustrates the JSON shape with synthetic offsets and bytes.
It supplies no audited range for an actual build.

```json
{
  "schema": "gaussian-instruction-review-v1",
  "binary": "<SHA256 of exact ELF>",
  "ranges_sha256": "<SHA256 of rattle-leaves-v1 file>",
  "instructions": [
    {
      "start": 4114,
      "end": 4118,
      "bytes": "f20f58c1",
      "operation": "energy",
      "inline_stack": ["gaussian::gaussian_pair"],
      "reason": "<trace both weighted components and the returned sum here>"
    }
  ]
}
```

Permitted operations are `far` for scalar subtraction, `first_exponent`,
`second_exponent`, `first_component` and `second_component` for scalar
multiplication, `energy` for scalar addition and `derivative` for scalar
multiplication or subtraction. Only binary64 SSE or AVX scalar instruction
starts are eligible. An invalid review stops attribution.

## Replay and integration

```sh
python3 -m bench.gaussian_leaf stream.bin dock.verdict identity.json records.json attributed.json \
    --identity-sha256 "$REVIEWED_IDENTITY" \
    --ranges ranges.json --review instruction-review.json --review-sha256 "$REVIEWED_INSTRUCTIONS"
```

Omit the final three review options for a replay with no attribution.
The original records must exactly match the sampler's serialized replay.
Every sample remains in the denominator, including library time and
unknown locations. The only change allowed is setting `inline` to false at
an approved instruction start. A PC inside the instruction remains unknown.

The coverage reviewer must regenerate the attributed file, confirm exact byte
equality, and bind its digest, the same raw stream, ELF and ranges in the
`cpu-coverage-v1` evidence. Review the collector, workload, proof actions
and exact Rattle verdict before pinning the final evidence digest. Archive
the original records, both reviews and all independent digest anchors.
`bench.coverage_samples` at `3fe54b6` checks its own manifest and does not
itself rerun this step.

The reported share estimates sampled CPU-clock PCs. Skid, timer resolution
and finite sample size limit its interpretation. An approved review is a
human assertion about instruction ownership. The opcode checks cannot
prove a source-level inline stack or the numerical meaning of a register.
Never infer a positive share from a symbol size, the synthetic tests or an
unreviewed disassembly.
