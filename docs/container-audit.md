# Offline runtime image audit

## Preflight decision

Base `8d8b12d3`. Use only synthetic archives and a local export of the
already available Linux amd64 Ubuntu 24.04 image. No build, pull,
container launch, push, registry or host credential inspection. Preserve
failed attempts. This is a packaging test with no new docking observations,
CPU attribution or proof claims.

Take a separately recorded image ID and an uncompressed, single-image
[Docker save archive](https://docs.docker.com/reference/cli/docker/image/save/).
Require the image config digest, an ordered one-to-one layer mapping and
all uncompressed layer SHA-256 digests to match the config. Reject unknown
or ambiguous members, inconsistent legacy metadata, unreadable payloads
and incomplete coverage. Check each layer before any overlay semantics.
A whiteout or overwrite cannot cancel a finding. Check metadata including
build history and JSON-decoded strings, paths, link targets and regular
payloads including embedded ELF strings. Do not extract or execute files.

Accept a complete clean synthetic control. Reject private path markers,
credential indicators, build arguments, version control, compiler caches,
controlled research inputs and ambiguous archives. Test that no private
marker, file name, command or exception text is printed. Report only
fixed classifications, counts and digests. A pass is a limited pattern
screen. It confers no publication permission and cannot establish absence
of sensitive data.


## Subsequent pilot and diagnostic amendment

After the Ubuntu control, the operator supplied a separate, already
built private pilot and an independently identified Python base. Use
their local exports only. No package execution. Check the exact ordered
prefix of uncompressed layer digests and full image history objects.
Retain the rejection on a single root directory header and the
subsequent replay. A layer may contain one directory called `.`.
The audit must still reject a dot file, duplicate root, dot-prefixed
alias and parent traversal. All four tests refer to archive names.
No member is materialized in the filesystem.

The pilot also caused findings in installed packages. Add retrospective
counts to separate ELF payloads, filename or header matches, and other
payloads. Summarize only a fixed set of Python package path hints.
Record build-argument positions as one-based history numbers. Test that
these diagnostics never change a blocked decision or print a path.


## How to repeat

Set `IMAGE_ID` to the full `sha256:…` config ID from a separate build
record. A registry manifest digest identifies a different object. Export
the already available local tag to a fresh private archive on Linux.
The reader uses only Python 3.12 standard library modules and needs no
daemon. Keep the archive immutable throughout the check.

```sh
umask 077
set -C
docker image save "$LOCAL_TAG" > image.tar
python3.12 -B -m scripts.container_audit image.tar --image-id "$IMAGE_ID" > audit.json
```

Only `screen_passed` exits zero. `blocked` means review the retained
archive privately. `incomplete` means the reader could not establish
coverage. Do not use partial counts for acceptance. Exit 1 in both cases.
Absence of a complete report is also a failure. Treat any later change
in archive SHA-256 as a new candidate. The synthetic suite,
`tests/test_container_audit.py`, is a private record, not included in
this release.

This reader accepts a narrow Docker 24 layout. The manifest must identify
one Linux amd64 config and all classic uncompressed layers. Legacy
directory IDs, parents, versions and repository entries must agree.
The [config DiffIDs](https://github.com/opencontainers/image-spec/blob/main/config.md)
must match every original uncompressed layer in order. Layer names
and bytes are scanned independently of the final filesystem. Link text
is inspected without following it. Metadata includes tar headers,
extension records, image config, history, legacy JSON and tags.
Reject unmapped content, aliases, duplicate JSON keys, unexpected padding,
compressed layer streams, sparse or unsupported members and other image
layouts. The reader limits metadata documents to 16 MiB, member headers
and zero end padding to 1 MiB each. Use a trusted local export in an
isolated process. This parser is not a sandbox for hostile inputs.

Counts are per archive member per classification. `metadata_findings`
covers outer members. `layer_sha256`, `layer_findings`, `layer_locations`
and `layer_components` use the same base-first order. Header and payload
hits can overlap. Package hints rely only on the path, including
`site-packages` and `dist-packages`. The path does not establish ownership.
`elf` uses the four-byte magic. `argument_entries` counts positions in the
config history, including records without a filesystem layer.
No build argument values are reported. Compare the base's pinned
`rootfs.diff_ids` and `history` objects against the corresponding prefixes
in the candidate config. Displayed Docker history strings can differ.

## Private pilot replay

At `43706bd4` all 50 synthetic tests passed on one low-priority Linux
CPU using Python 3.12.2. Both real exports were **blocked**.
Docker 24.0.9 exported the Ubuntu control with one layer and 3,442
members. It triggered 16 credential patterns, 14 path patterns and
two argument records. These broad matches can include public OS code.

The pilot config `9321591c…` identified seven layers, 9,039 members,
7,152 regular files, 997 ELF headers and 16 whiteouts. The pinned
Python base config `979e6168…` matched the first four DiffIDs and all
ten initial history objects. The 12 additional history entries included
argument matches at overall positions 12, 13, 14 and 20.

| Pilot scope | Credential patterns | Internal path patterns | Research data patterns |
| --- | ---: | ---: | ---: |
| Base layers 1–4 | 86 | 13 | 0 |
| Layer 5 | 25 | 13 | 17 |
| Layers 6–7 | 0 | 0 | 0 |

Layer five matches were confined to Python package paths. Of the 17
research data indicators, 14 matched RDKit member headers and three
matched ELF payloads in its library directory. Ten of the 13 path
indicators were inside ELF files. These observations warrant package,
build argument and distribution rights review. No pattern is exempted
based on an apparent source. Private log and archive manifest SHA-256
`94404c66f7e6505db9076149c600c443eb52498165c099a1a59b263111875ea8`
includes the earlier failed runs and the final `*-detail.json` reports.

This audit matches a finite vocabulary, including common host roots,
private project markers, Git and compiler artifacts, credential-like
assignments, molecular file suffixes and format markers. It does not
interpret arbitrary encoded text, nested compressed package contents,
encrypted data or opaque proprietary formats. It cannot infer source
rights, inspect omitted builder history, identify every secret, or
replace inventory and independent review. No publication or runtime
qualification follows from these results.
