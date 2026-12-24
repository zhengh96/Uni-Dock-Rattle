# Native source and compiler identity

Use a trusted copy of [the checker](../scripts/native_identity.py). Run it
before and after a build with Python 3.12. The check reads the trees without
creating or refreshing their Git indexes, bytecode caches or revision files.
Keep the expected revisions and export pins in the build controller.

## Git worktrees

From a reviewed checkout, obtain SHA-256 pins for the committed trees.
The pin command reads Git objects only. Check the project commit against the
reviewed PR or merge commit. Check the toolchain against the pinned version.

```sh
source versions.env
git rev-parse HEAD
python3 -I -B scripts/native_identity.py --git-pin .
python3 -I -B scripts/native_identity.py --git-pin --toolchain \
  --expect-revision "$RATTLE_REV" ../toolchain
```

Omit `--git-pin` to verify the actual files. In a worktree, staged changes,
missing paths, changed bytes, changed executable bits and untracked source
files fail the check. The scan includes ignored files outside known outputs,
even when Git's index would suppress a change. It includes Python, Rattle,
AnTT, specifications, proofs, Bazel rules and dependency metadata.

## Exports without Git

Create exports on the trusted side and pass the pins separately as
`UNIDOCK_SOURCE_SHA256` and `RATTLE_SOURCE_SHA256`. Each root must hold the
exact commit in `.revision`. The marker alone is insufficient. Preserve
symlinks and executable bits.

For the project, `git archive` writes `.revision` itself: the tracked file
holds the placeholder `$Format:%H$` and `.gitattributes` marks it with
`export-subst`. A checkout is identified by its `HEAD` instead. The archive omits
files marked `export-ignore`, so its pin covers only the exported records.
`--git-pin --archive` derives that pin from Git objects. It requires each
exported file to equal its committed blob and `.revision` to name the
archived commit. An example for an empty project export directory follows.

```sh
set -euo pipefail
rev=$(git rev-parse HEAD)
pin=$(python3 -I -B scripts/native_identity.py --git-pin --archive --expect-revision "$rev" .)
git archive "$rev" | tar -xf - -C "$PROJECT_EXPORT"
export UNIDOCK_SOURCE_SHA256="$pin"
python3 -I -B scripts/native_identity.py --expect-revision "$rev" "$PROJECT_EXPORT"
```

A checkout also accepts its archive pin, and still checks every file of
the checkout against the commit.

### Starting a new history from a reviewed tree

A source download is a build input. Committing it as-is would freeze the
expanded marker and make every later download name the wrong commit.
For a new root commit, stage the reviewed file **tree** with the literal
`$Format:%H$` in `.revision`, preserving the export rules, paths, executable
bits and symlinks. Check the index before committing. In the new checkout,
repeat the export and pin check above with a fresh empty directory. The
download must name the new commit and match its own independently derived
archive pin. Keep the original export and its pin separate.

### Toolchain exports

At toolchain commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, the complete
Git tree contains 59,151 files and links. The historical export kept these
paths and excluded the `antt/mathlib` subtree, including its `grh` directory.
The separate `antt/third_party/mathlib` files remain in the export.

```sh
pin=$(python3 -I -B scripts/native_identity.py --git-pin --deployed-toolchain \
  --expect-revision "$RATTLE_REV" ../toolchain)
git -C ../toolchain archive "$RATTLE_REV" LICENSE NOTICE antt rattle x86-model \
  ':(exclude)antt/mathlib' | tar -xf - -C "$TOOLCHAIN_EXPORT"
printf '%s\n' "$RATTLE_REV" > "$TOOLCHAIN_EXPORT/.revision"
export RATTLE_SOURCE_SHA256="$pin"
python3 -I -B scripts/native_identity.py --toolchain \
  --expect-revision "$RATTLE_REV" "$TOOLCHAIN_EXPORT"
```

| Toolchain selection | Entries | SHA-256 of versioned inventory |
|---|---:|---|
| Full Git tree | 59,151 | `4215484eac29d29b5894eae9de0b77c035b684dda4b95a0a1e1a2f0fe964d1cd` |
| Historical export | 47,652 | `e3e063ccfa37835c4947184a8970992b4ee4e125cea432ab60cc21c198fd2057` |

The deployed inventory matched the selected Git records byte for byte.
Selection applies only when deriving a pin from Git. A complete Git worktree
can confirm its committed export pin and still verifies every checked-out
file. An archive must match its own pin exactly, including any extra files.

## Release package and the approved candidate

The release retains the 55 native inputs of the FIRSTCOLD01 candidate
with manifest SHA-256
`b948c7a23f16efe5b9c5bbde301a8ac4bb51e57e455c02ae8bff67d496eb28c6`
and release-program manifest
`54f55373012b6a95aa99b2a47182f0435afa593fbb3260e9436c925434bcb77e`.

The proof inventories differ. FIRSTCOLD01 had 355 files. A subsequent
356-file baseline introduced the Cartesian crop proof and changed the
roundoff module list, CI script and audit driver. Its manifest SHA-256 was
`ce03d0e880f7dc7539f15855dd22ee8bf22a13921840a6c116be700ceea36675`.
The current 356-file inventory differs from that baseline only in
`scripts/proof_audit.py`, which runs the checks in parallel. Its manifest
SHA-256 is `cfd73cb863357d461748521e08df481bc68b79b6fc0158caa6277080e31a2938`.
The packaging review checks both inventories. Re-run the proof gate for
the release to obtain its own verification record.

Version 0.1.0 renames the Python package. `unidock_rattle` is the project
package and `unidock_engine` is a compatibility shim. The host files grow
from 17 to 21. Their digest moves from the approved package
`8367760450d60243c3d35a45e6b4619b8dcf8f58d1d60ef33bf2bf21e8bb6537` to the
renamed package
`955d338e98247d907fd17e8fc72fe91da6d84c3de6d6990a64a8a5154da3eba8`.
Adding the optional `thorough` preset changes only `ud2/cli.py` among
those 21 files. Their current digest is
`c813647c35cd2a418f9003a234f6252669d385ae9242891c6a8bdf21f861b65b`.
FIRSTCOLD01 approval covers only the 17-file package. Tests bound to
that record skip on the current release package, naming the approved
and current digests. Any other host digest fails them. The release tree
has no approval chain of its own beyond this.

## Inventory format and limits

Hash the version string `native-source-v1`, the role `project` or `toolchain`
and the lowercase 40-digit revision, each followed by a NUL byte. Append
the exact output of `git ls-tree -rz --full-tree REV` for the selected
files before finalizing SHA-256. Each record binds a path, Git mode and
Git blob object ID. The verifier re-creates the pinned repositories' SHA-1
blob IDs from file bytes or symlink text. The outer digest therefore
inherits the content-identity assumptions of these Git repositories.
For an independent check of a full project pin, use Bash and Git.

```sh
set -o pipefail
rev=$(git rev-parse HEAD)
{ printf 'native-source-v1\0project\0%s\0' "$rev"; git ls-tree -rz --full-tree "$rev"; } | sha256sum
```

The project excludes its root `build/`, `runs/`, `.venv/`, `.pytest_cache/`
and generated `MODULE.bazel.lock`. The toolchain excludes `rattle/build/`,
`antt/target/` and `x86-model/.lake/`. The checker also excludes Python
bytecode under `__pycache__` and Bazel convenience links at the module
root. The tracked `rattle/MODULE.bazel.lock` and
`rattle/compiler/backend/build/` stay in scope.

[bootstrap.sh](../scripts/bootstrap.sh) checks the installed compiler against
the regular executable files `rattle/build/stage4/rattle` and
`rattle/build/stage5/rattle`. A missing or divergent stage fails the
preflight without replacing the existing compiler. Use an isolated clean
toolchain for a fresh bootstrap. The upstream bootstrap additionally
compares the two stage directories. The preflight establishes executable
byte agreement only. It cannot authenticate the build process or prove
that Bazel used this compiler, and snapshot comparisons cannot detect a
transient edit restored between checks. Bind the execution log, contracts,
theorem, typing and verdict to the final executable separately.

## Compiler arguments and declared dependencies

The shared checker reads the pinned Rattle proof commands from Bazel 9
SpawnExec records. A file in the sandbox can be unused. Each typing and
verdict command must consume the declared theorem or typing files once as
positional arguments. A file supplied to `--bodies` can only guide the
optimizer. It supplies no theorem. For both Gaussian and physics libraries
the contract and theorem commands must read the expected source tree,
AnTT mapping and contract arguments. The physics contract, theorem and
typing commands must all consume the same Gaussian contract.

A separate body action must read that same library source, including its
Rust modules. The capture checks both the typing output and the body file
against the verdict inputs. Each declared body must appear exactly once
under `--bodies`. Dock, fixed and numeric programs require both libraries.
The Gaussian-only probe requires just its own library. The contact probe
depends on neither. The Gaussian coverage replay additionally matches its
reviewed source to the body action and that action's output to the sampled
verdict. This does not map inline physics functions to CPU samples.

The checker also matches the compiler tool digest, subcommand, crate and
primary output. New option forms require reviewing the pinned driver and
Bazel rules before accepting evidence.

Run `python -m pytest -q tests/test_native_actions.py tests/test_coverage_samples.py tests/test_rattle_actions.py`.
The fixtures include a declared typing input omitted from a verdict,
a path used only as an option value and a different output path. These
checks establish relationships in an execution log. Only an authenticated
build can establish the origin of the log and the compiler itself.
