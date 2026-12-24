"""Read-only checks for the documented fresh checkout and sibling toolchain."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tomllib

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import native_identity, preview_build_input as build, stage


PROGRAMS = ("awk", "bash", "bazel", "cargo", "diff", "find", "gcc", "git", "grep",
            "ld.bfd", "nproc", "python3", "realpath", "rustup", "sed", "sha256sum", "taskset", "xargs")
PORTABLE = ("examples/portable/run.py", "examples/portable/check.py", "examples/tyk2/run.py")


def encode(record):
    return (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()


def prerequisites(root, tc):
    if os.uname().sysname != "Linux" or os.uname().machine != "x86_64":
        raise ValueError("expected x86-64 Linux")
    flags = [line.split() for line in Path("/proc/cpuinfo").read_text().splitlines()
             if line.startswith("flags")]
    if not flags or not all("avx2" in row for row in flags):
        raise ValueError("expected AVX2")
    if sys.version_info[:2] != (3, 12) or not hasattr(sqlite3.Connection, "deserialize"):
        raise ValueError("use Python 3.12 with SQLite serialization")
    missing = [name for name in PROGRAMS if shutil.which(name) is None]
    if missing:
        raise ValueError("missing from PATH: " + ", ".join(missing))

    bazel = build.EXTERNAL["bazel"]
    rust = build.EXTERNAL["rust"].replace("/", "-")
    if any((path/".bazelversion").read_text().strip() != bazel for path in (root, tc/"rattle")):
        raise ValueError("expected both Bazel pins to select " + bazel)
    config = tomllib.loads((tc/"antt/rust-toolchain.toml").read_text())
    if config["toolchain"]["channel"] != rust:
        raise ValueError("AnTT and project Rust pins disagree")
    for key, expected in (("RUSTUP_TOOLCHAIN", rust), ("USE_BAZEL_VERSION", bazel)):
        if os.environ.get(key, expected) != expected:
            raise ValueError(f"unset {key} or use {expected}")
    if (root/(os.environ.get("RATTLE_ROOT") or "../toolchain")).resolve() != tc.resolve():
        raise ValueError("RATTLE_ROOT must select the same ../toolchain as scripts.native_pair")

    runtime = {}
    for pin in (root/"requirements.txt").read_text().splitlines():
        name, expected = pin.split("==")
        if version(name) != expected:
            raise ValueError("install the pinned runtime dependency " + pin)
        runtime[name] = expected
    return dict(bazel=bazel, rust=rust, python=sys.version.split()[0],
                sqlite=sqlite3.sqlite_version, runtime=runtime, found=list(PROGRAMS))


def check(root, revision, before_sha256=None):
    tc = root.parent/"toolchain"
    stale = [root/"build", root/"MODULE.bazel.lock"]
    if before_sha256 is None:
        stale.append(tc/"rattle/build")
    for path in stale:
        if path.exists() or path.is_symlink():
            raise ValueError(f"use a fresh workspace, preserve existing {path}")
    project = native_identity.identity(root, toolchain=False)
    toolchain = native_identity.identity(tc, toolchain=True)
    if project["revision"] != revision or toolchain["revision"] != build.EXTERNAL["rattle"]:
        raise ValueError("project or Rattle revision differs from the requested pair")
    programs = prerequisites(root, tc)
    for script in (root/"scripts/bootstrap.sh", tc/"rattle/bootstrap.sh", tc/"rattle/bootstrap/for-musl.sh"):
        if not script.is_file() or not os.access(script, os.X_OK):
            raise ValueError(f"missing executable script {script.name}")
    for path in (tc/"antt/Cargo.lock", tc/"rattle/bootstrap/steps.sh", *(root/name for name in PORTABLE)):
        if not path.is_file():
            raise ValueError(f"missing input {path.name}")
    if not (tc/"x86-model/x86-user").is_dir():
        raise ValueError("missing x86 model")

    # Load the real release driver's Python dependency chain, without running it.
    from scripts import native_pair

    native, manifest = build._snapshot(root, "release-programs")
    for name, mutation in native_pair.MUTANTS.items():
        if native[mutation.crate+"/src/lib.rt"].count(mutation.before.encode()) != 1:
            raise ValueError("missing or ambiguous native negative control " + name)
    report = dict(schema="preview-first-check-v1", phase="before", qualified=False,
                  project=project, toolchain=toolchain, programs=programs,
                  native_manifest=sha256(manifest).hexdigest(), native_files=len(native),
                  controls=len(native_pair.MUTANTS), host_files=len(stage._host_files()),
                  portable={name: stage.sha(root/name) for name in PORTABLE})
    if before_sha256 is not None:
        if sha256(encode(report)).hexdigest() != before_sha256:
            raise ValueError("before digest differs, review source and dependency drift")
        report.update(phase="ready", before_sha256=before_sha256,
                      compiler=native_identity.verify_bootstrap(tc))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for phase in ("before", "ready"):
        command = commands.add_parser(phase)
        command.add_argument("--revision", required=True)
        if phase == "ready":
            command.add_argument("--before-sha256", required=True)
    args = parser.parse_args()
    sys.stdout.buffer.write(encode(check(stage.ROOT, **vars(args))))


if __name__ == "__main__":
    main()
