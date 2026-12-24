# Dock one TYK2 ligand on a CPU

This example runs two short searches of ligand EJM42 with a fixed seed.
It uses the packaged `bin/ud2` command and its native Rattle executable.
The two prepared DMS databases are the only inputs from Uni-Dock.
No reference build, private benchmark corpus or GPU is required.

## Prepare the package and the data

Start with an [installed CPU package](preview-runtime.md#use-an-existing-package)
and its active Python 3.12 environment. If you need to build a package first,
follow the [Linux build instructions](../README.md#build-the-native-cpu-package).
In the same Bash session, keep `project` set to the absolute path of the
trusted source tree and `package` to the absolute path of the installed
package. Obtain `manifest_sha` from the trusted builder or your successful
build log. A digest calculated from a download cannot establish its origin.

```bash
set -euo pipefail
umask 077
[[ $project = /* && $package = /* && $manifest_sha =~ ^[a-f0-9]{64}$ ]]
(cd "$package" && printf '%s  manifest.json\n' "$manifest_sha" | sha256sum -c -)
source "$project/versions.env"
example="$project/examples/tyk2/run.py"
test -f "$example"
work=$(mktemp -d)
cd "$work"
pwd
```

Obtain the two files directly from the [pinned upstream fixture](https://github.com/dptech-corp/unidock-agent/tree/bd2c5a876ac95e2047f53b2faf5c34325614fa6e/unidock/unidock_engine/test/data/ff_minimize/tyk2)
if you have permission to use them. Redistribution permission is unresolved.
Keep the databases and generated structures out of Git and release packages.
If you already have the two files, set `data` to their directory and skip
this download. The example verifies both SHA-256 digests before execution.

```bash
data="$work/data"
mkdir "$data"
url="https://raw.githubusercontent.com/dptech-corp/unidock-agent/$UNIDOCK_REV/unidock/unidock_engine/test/data/ff_minimize/tyk2"
for name in ligand_ejm42_enriched.dms receptor_enriched.dms; do
    curl --fail --location "$url/$name" --output "$data/$name"
done
```

To follow the [README example](../README.md#run-a-prepared-example) with
these two files, set `source="$data"` in this shell. The commands below
use `data` directly.

## Run and inspect

```bash
python -I -B "$example" "$package" "$data" "$work/tyk2" --manifest-sha256 "$manifest_sha"
cat "$work/tyk2/summary.json"
```

The [example](../examples/tyk2/run.py) verifies the package inventory against
the pinned manifest, requires the `rattle` build type and starts each search
in a fresh directory. Each run uses one CPU, seed 12345, free search in a
22 Å cube, four chains, eight Monte Carlo steps, five optimization steps
and eight refinement steps. Each run retains its own `input.yaml`,
`console.log` and `out/ligand_ejm42_enriched_1.sdf`. A failed process,
120-second timeout, rejected input, invalid pose or differing SDF fails the
example. Keep the logs and choose a new destination before retrying.

To run the generated YAML directly, keep the same virtual environment
active and use another empty working directory. Input paths are absolute.
The output directory is relative to the process working directory.

```bash
mkdir "$work/manual"
cd "$work/manual"
env -u PYTHONPATH -u PYTHONHOME PYTHONNOUSERSITE=1 PYTHONPYCACHEPREFIX="$PWD/cache" \
  "$package/bin/ud2" "$work/tyk2/run-1/input.yaml"
cmp out/ligand_ejm42_enriched_1.sdf "$work/tyk2/run-1/out/ligand_ejm42_enriched_1.sdf"
```

## What a successful run establishes

The summary records the manifest, engine, inputs and output hashes, the RDKit
version and one to three poses per search. An independent SQLite and RDKit
reader compares the ordered elements and bond graph with the input, checks
the empty ligand name and zero-based pose indices, and requires finite 3D
coordinates and a heavy-atom displacement above 0.0001 Å. The Vina pose
score must agree with the sum of inter, intra and penalty within the four
fields' rounding allowance of 0.002 kcal/mol plus a small arithmetic tolerance.
The affinity and binding free energy fields must agree. Both output files
must be byte-identical for this package and environment.

This fixture has been used throughout development. Its receptor has
[inconsistent hydrogen labels](../README.md#reference-evidence) on 2,314 of
4,667 particles. The displacement in `input_heavy_rmsd` uses the original
coordinates without fitting or symmetry correction. It detects unchanged
input poses. It cannot measure crystal pose recovery. The check exercises
software compatibility and local repeatability only. Docking quality,
performance and verified CPU time share remain unmeasured by this example.
