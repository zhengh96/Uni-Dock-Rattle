# Rerunning a batch

Use a new output directory when possible. Use only one writer and do
not modify outputs during a run. Read the files after successful exit.
A directory reader can see intermediate results during replacement.

The host writes all drafts and checks for stale batch names first.
Before replacing an existing file, it keeps a hard link to its directory
entry in a private sibling directory. The link preserves a symlink itself,
including a relative target. A directory, special file or failed snapshot
prevents publication. Existing files require a filesystem and permissions
that allow hard links. New names do not.

On a rename error or keyboard interrupt the host checks the attempted
names in reverse order, including the name that reported failure.
It restores previous entries and removes newly published names.
If restoration itself fails, the error identifies unresolved paths
and the recovery directory when one exists. Preserve that directory
and inspect the reported paths before retrying. Use a fresh output
directory for the next run. A crash, power loss, an interrupted recovery
or a concurrent writer can leave a partial batch. No cross-file atomic
visibility or durability guarantee is provided.

## PUBLISH01

At `55969cb6` a real directory at the second destination left the first
file changed. Seven controls in the three-group test failed on the old
writer. An initial implementation missed an error delivered after the
rename and a single FIFO. Five additional tests reproduced those failures.
The [regression suite](../tests/test_publish_batch.py) uses synthetic
responses, the actual SDF writer and real temporary directories.

The separate executable check is a historical summary that cannot be
replayed from this tree. It used the pinned SPLIT01 input directory and
binary and the replay reader `bench/publication_replay.py`, all private
records, not included in this release. The reader substituted a capacity
of 364401 bytes to obtain three groups, then injected a filesystem error
before the third replacement. The two seeds were 42 and 43. Each
execution used the same retained numerical program. The caller and file
handling were the subjects of the comparison. The fixture has known label
conflicts and gives no evidence on quality, performance, proof coverage
or the frequency of publication failures.

The included regression tests run from the project root.

```sh
python3 -B -m pytest -q tests/test_publish_batch.py tests/test_stale_outputs.py
```

On Linux with `d7ecd7fb`, all three SDF digests after the injected error
matched seed 42. Retrying yielded all three clean seed 43 digests. The
report hash was `fb3e5f6ec1f264e7c82f3a348fda21f641dd2c05c34c5485ae883f92a1dcd9d9`.
Replacing only `ud2/runner.py` in a disposable export with the version
at `55969cb6` left two files from 43 and one from 42. That check
exited 1 with report hash
`c3cc42456b65406f4f4e27bb1a058cfb660681daace2a8acf27a372ac4faf604`.
The initial, clean control and final retry matched across versions.
