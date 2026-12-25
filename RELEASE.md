# Uni-Dock-Rattle 0.1.0 CPU development preview

This public preview targets Linux x86-64 with AVX2. It provides the source,
Rattle build materials, a CPU package workflow and Docker runtime materials.
The native engine is compiled from the pinned Rattle toolchain and exposes the
Uni-Dock-compatible `ud2` launcher and Python API.

The source snapshot is the C candidate
`6ed2096608f4cf076871400892c3f65b96443c93`. Verify the published SHA-256
manifest before using a package or image. The package and image are intended
for development use. They do not establish the final five-part replacement
acceptance.

The checked release includes development tests, standalone Rattle proofs and
targeted negative controls. The proof records cover the stated modules and
their assumptions. They do not prove every docking trajectory, physical
binding result, ranking decision or optimization stopping point.

The release also contains `unidock-rattle-0.1.0-cpu-preview-image.tar.gz`, a
Docker save archive built from candidate C. Its SHA-256 is
`cf9e237b8b6716cbfa9c76ddb57ef4a4fa371682f62e01c7e0743c57f274eceb`. Load the
archive with `docker load` on Linux x86-64 with AVX2. The runtime image was
executed as UID 65532 with a read-only root, no network and dropped
capabilities. The finite image audit returned `blocked` on generic
base-image, Python and RDKit vocabulary matches. Package binding matched
candidate C, and an exact scan found no internal paths, private repository
names, GitHub tokens or OpenSSH private-key markers. This preview does not
claim that the finite audit passed.

The same image is available from Docker Hub as
`docker.io/zhengh96/unidock-rattle:0.1.0-cpu-preview`. Its Docker Registry
manifest digest is
`sha256:35eef2485874d701507bc9beb774163e2e6b2ef094d9fa44d51289fa0a0838f0`.
The GitHub archive remains the offline delivery and checksum-pinned option.

Use the synthetic first-run guide before providing real prepared DMS inputs.
Real inputs, output poses and benchmark records remain the responsibility of
the user. The CPU preview has no GPU backend and does not prepare raw
structures. `rng_period` is unsupported and `benchmark_one` remains a
placeholder.

See `NOTICE`, `THIRD_PARTY_NOTICES`, `LICENSE` and the linked build and
runtime guides for source and dependency notices.
