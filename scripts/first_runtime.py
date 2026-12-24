"""Read-only identity check from a direct native release to an example replay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.corpus import unique
from bench.coverage_samples import _actions
from scripts import example_replay, native_identity, native_pair, preview_build_input, stage
from scripts.native_actions import _step
from scripts.preview_consumer_4dd4 import encode, read, require


def pinned(path, digest):
    raw = read(path)
    require(sha256(raw).hexdigest() == digest, "wrong digest for " + path.name)
    return json.loads(raw, object_pairs_hook=unique)


def is_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def release_image(ready, native, *, ready_sha256, job_sha256, native_sha256):
    report = pinned(ready, ready_sha256)
    source = native_identity.identity(stage.ROOT, toolchain=False)
    require(report["schema"] == "preview-first-check-v1" and report["phase"] == "ready"
            and report["qualified"] is False and report["project"] == source,
            "expected a ready report for this checkout")
    before = dict(report, phase="before")
    compiler = before.pop("compiler")
    # _actions otherwise infers the compiler from the first logged action.
    require(is_digest(compiler) and is_digest(report["toolchain"]["sha256"]),
            "missing compiler or toolchain digest")
    before_pin = before.pop("before_sha256")
    require(sha256(encode(before)).hexdigest() == before_pin, "different preflight")
    profile = "release-programs"
    inputs = preview_build_input.manifest(stage.ROOT, profile)
    require(report["native_manifest"] == sha256(inputs).hexdigest()
            and report["toolchain"]["revision"] == preview_build_input.EXTERNAL["rattle"],
            "different native inputs")
    job = pinned(native/"job.json", job_sha256)
    targets = preview_build_input.TARGETS[profile]
    require(job["source"] == source["revision"] and job["source_sha256"] == source["sha256"]
            and job["toolchain"] == report["toolchain"]["revision"]
            and job["toolchain_sha256"] == report["toolchain"]["sha256"]
            and job["compiler"] == compiler and job["diagnostic_stage2"] is False
            and job["command"][-len(targets):] == targets, "different or diagnostic build job")

    summary = pinned(native/"native.json", native_sha256)
    hashes = summary["artifacts"]
    require(hashes == json.loads(read(native/"hashes.json"), object_pairs_hook=unique),
            "inconsistent artifact inventory")
    codes = summary["exit_codes"]
    require(codes.keys() == summary["mutations"].keys() == native_pair.MUTANTS.keys()
            and all(type(code) is int and code == 1 for code in codes.values()),
            "incomplete native control summary")
    raw = read(native/"actions.json")
    require(sha256(raw).hexdigest() == summary["log"], "different actions")
    actions = _actions(raw, compiler=compiler)
    _, (_, image) = _step(actions, "//dock:dock", "Verdict", "dock/dock.verdict")
    for name in ("dock", "dock.verdict"):
        require(hashes["dock/"+name] == image == sha256(read(native/name)).hexdigest(),
                "dock differs from the build verdict")
    return source, image


def verify(ready, native, package, ligand, receptor, dest, *, center,
           ready_sha256, job_sha256, native_sha256, receipt_sha256):
    # The existing replay API launches when receipt_sha256 is None.
    require(is_digest(receipt_sha256), "a saved receipt digest is required")
    require(native.absolute() == native.resolve(strict=True), "linked build directory")
    source, image = release_image(ready, native, ready_sha256=ready_sha256,
                                  job_sha256=job_sha256, native_sha256=native_sha256)
    files = {key: stage.sha(stage.ROOT/key) for key in stage._host_files() + stage._rights_files()}
    files[example_replay.DOCK] = image
    manifest = sha256(encode(dict(build="rattle", sha256=files))).hexdigest()
    launcher = files[example_replay.LAUNCHER]
    example_replay.replay(package, ligand, receptor, dest, center=center,
                          manifest_sha256=manifest, launcher_sha256=launcher,
                          dock_sha256=image, receipt_sha256=receipt_sha256)
    return dict(schema="first-runtime-v1", qualified=False, revision=source["revision"],
                source_sha256=source["sha256"], ready_sha256=ready_sha256, job_sha256=job_sha256,
                native_sha256=native_sha256, manifest_sha256=manifest, launcher_sha256=launcher,
                dock_sha256=image, receipt_sha256=receipt_sha256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ready", "native", "package", "ligand", "receptor", "dest"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--center", nargs=3, type=float, required=True)
    for name in ("ready", "job", "native", "receipt"):
        parser.add_argument("--"+name+"-sha256", required=True)
    try:
        result = verify(**vars(parser.parse_args()))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(encode(result))


if __name__ == "__main__":
    main()
