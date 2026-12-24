# A CPU search with generated inputs

## Try it outside the checkout

Start in the trusted project root with Bash, GNU coreutils and an
[existing Linux x86-64 AVX2 runtime](preview-runtime.md#use-an-existing-package).
Use CPython 3.12 with SQLite serialization enabled, RDKit and PyYAML.
Set `package` to an absolute path to an intact native package and
`manifest_sha` to the manifest SHA-256 from an independent trusted build
record. The three trusted scripts below can also be supplied together
without the checkout. Keep the relative paths shown. The TYK2 script
supplies shared package and SDF checks. No TYK2 inputs are used.

```bash
set -euo pipefail
umask 077
[[ "$package" = /* && "$manifest_sha" =~ ^[0-9a-f]{64}$ ]]
py=$(python3.12 -I -B -c 'import sys; print(sys.executable)')
work=$(mktemp -d)
cp --parents examples/portable/run.py examples/portable/check.py examples/tyk2/run.py "$work/"
cd "$work"
pin=$(PATH="" "$py" -I -B examples/portable/run.py run "$package" result \
      --manifest-sha256 "$manifest_sha")
printf 'Save this receipt SHA-256 separately  %s\n' "$pin"
PATH="" "$py" -I -B examples/portable/check.py "$package" result \
    --manifest-sha256 "$manifest_sha" --receipt-sha256 "$pin" > verified.json
cmp result/receipt.json verified.json
cat verified.json
```

Open `result/run-1/out/propane_1.sdf` to inspect the poses. The generated
databases are under `result/data`. Each run retains its own `input.yaml`,
`console.log` and `ud.log`. The destination must be new. A command failure
or timeout (120 seconds per invocation) leaves the partial directory for
inspection. Choose another destination for a new attempt.

## Independent readback

For a later review retrieve the two digests from separate trusted records.
Use the `check.py` command above with quiescent copies of the package and
result directory. It checks package contents against the manifest, compares
both the manifest and the numerical executable to the saved result, and
requires separate files for the two SDFs. It reads no upstream data and
runs no commands from either directory. The original two readers regenerate
both SQLite inputs and YAML in memory, check output files and hashes and
reconstruct the receipt. Use the same scripts and Python environment for
matching serialization and recorded SQLite and RDKit versions.

If the package is unavailable, the original two `run.py` files still
support a narrower integrity check of the example alone.

```bash
PATH="" "$py" -I -B examples/portable/run.py verify result "$pin" > example-only.json
cmp result/receipt.json example-only.json
```

That command trusts the saved package identities and accepts identical
hard-linked output bytes. Preserve the two separate output files for
package-aware review. Neither check proves that two invocations actually
occurred, identifies the builder or validates the native gate. Retain
the original execution and build records separately. The
gate-to-example check (private record, not included in this release) uses a different TYK2 protocol.

## Check design

This is a check of the installed interface. Verified Rattle
CPU time share is **unmeasured**. It supplies no evidence about docking
quality, physical validity, performance or suitability for release.
The exposed TYK2 example and its installation results are known.

Use the [historical 0ffef7d package and external manifest digest](preview-runtime.md#identity-and-limits)
on one Linux CPU with the installed Python dependencies. Copy only the
portable example and the existing TYK2 checker code to a new directory.
No upstream repository, upstream executable, external structures,
compiler or GPU is needed. The package has already been built.

Construct three uncharged carbon atoms forming a bent propane skeleton
with two single bonds and no torsions. Surround the origin by six
independent hydrophobic carbon sites at slightly asymmetric positions.
All positions in Å are authored here. The pocket is an artificial
interaction field without protein chemistry. Run two single-worker
free searches with identical inputs and seed in separate new directories.
Require one to three finite, moved poses in score order, the ordered
ligand graph, the original triangle geometry to SDF precision, consistent
score fields and a nonzero interaction. Require byte-identical SDFs.
Keep diagnostic logs and failed attempts. Check the saved files again
without the package or an executable search path. Challenge a wrong
manifest pin, reused output and altered artifacts. Do not transfer any
result to a different package.

The search uses seed 12345, four chains, eight Monte Carlo steps,
five optimization steps and eight refinement steps in a 12 Å cube.
RDKit reads the output independently of the search. The checker requires
the centroid in the box and all three pair distances within 0.000174 Å
of the input. Each endpoint's coordinate rounding can contribute up to
√3 × 0.00005 Å to the distance error. The reported displacement is the
root mean square over corresponding atoms without alignment to the input.
There is no experimental reference pose.

## Observed with the historical package

Driver revision `9bc7700` ran with the existing `0ffef7d` package on
one Linux CPU, CPython 3.12.2, SQLite 3.46.0, PyYAML 6.0.5 and RDKit
2026.09.3. Only the two scripts and a copy of the package were staged
in the working directory. The executable search path was empty.
Each invocation returned the same three poses in identical SDF bytes.

| Pose index | Pose score | Displacement from input (Å) |
|---:|---:|---:|
| 0 | −0.692 | 4.464584 |
| 1 | −0.630 | 5.483384 |
| 2 | −0.516 | 5.637373 |

| Artifact | Observed SHA-256 |
|---|---|
| Package manifest | `e386faccde8dc3f1fc951a6f11b8f50b403351046db33d9069752897f3e44e15` |
| Native executable | `47cbcc985f2107c3bbf598e0c3922b49cd7591fc941d750bed0ad7b2eb657308` |
| Each SDF | `0fd55e8f1c20808cf15dbb3980ff94d0310dd0c95f4e977f4739b9142ec6d95d` |
| Receipt and offline reconstruction | `f00950ba471a8baeb095033474536817e1fc157a6896d7390ea54e4138b279ed` |

The run and the offline check each exited 0. The latter reproduced the
receipt byte for byte after the package was moved away and the result
directory renamed. A wrong manifest digest and a reused destination each
produced exit 2. Three separate copies with an extra SDF, a changed
ligand input or a damaged second SDF also each produced exit 2.
These observations cover a preinstalled environment and this specific
historical binary. A new build or clean installation needs its own check.

At `8ffb583`, a fresh directory containing just the trusted scripts,
the historical package copy and the archived synthetic result passed
the independent readback on one Linux CPU with an empty executable
search path. The reconstructed receipt matched the digest above.
Substituting a hard link for the second SDF preserved that digest
and passed the example-only check. The package-aware check rejected
the alias and each incorrect external digest with exit 2 and no stdout.
The [synthetic controls](../tests/test_preview_portable.py) also reject
another valid package with the same engine and a receipt with a different
engine even when its own digest is updated. This was a readback only.
