"""Check a native release and two offline TYK2 searches against independent pins."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from bench import community_input
from examples.tyk2 import run as demo
from scripts import native_identity, release_receipt


def _release(job, revision, source_sha256, gate_sha256):
    if release_receipt.verify(job, gate_sha256) != 0:
        raise ValueError("native gate failed")
    record = release_receipt._read(job / "receipt.json")
    if (type(record["returncode"]) is not int or record["returncode"] != 0
            or record["signal"] is not None or record["error"] is not None):
        raise ValueError("inconsistent successful gate receipt")
    times = (record.get("started_utc"), record.get("ended_utc"))
    if not all(isinstance(value, str) for value in times):
        raise ValueError("missing gate timestamps")
    start, end = map(datetime.fromisoformat, times)
    if start.tzinfo != timezone.utc or end.tzinfo != timezone.utc or end < start:
        raise ValueError("inconsistent gate timestamps")
    if record["source"] != dict(revision=revision, sha256=source_sha256):
        raise ValueError("gate differs from the planned source")

    # Recheck the complete export, including sources outside the staged package.
    # Do not run Git, import code from the job or trust a pin in its environment.
    project = job / "project"
    marker = release_receipt._file(project / ".revision")
    if native_identity._revision(marker.read_bytes().decode("ascii")) != revision:
        raise ValueError("wrong exported revision")
    rows = native_identity._inventory(project, toolchain=False, checkout=False)
    if native_identity._digest(revision, False, rows) != source_sha256:
        raise ValueError("changed source export")

    # The native reader requires one CI directory and matches dock to dock.verdict.
    ci, = (project / "build").glob("ci-rattle.*")
    package = ci / "release"
    manifest = record["files"][str((package / "manifest.json").relative_to(job))]
    engine = demo.check_release(package, manifest)
    if release_receipt._read(ci / "tyk2/summary.json")["inputs"] != demo.INPUTS:
        raise ValueError("different gate and example TYK2 inputs")
    return manifest, engine


def verify(job, example, *, revision, source_sha256, gate_sha256, example_sha256):
    """Read quiescent copies. Match package bytes, without inferring execution history."""
    if not re.fullmatch("[0-9a-f]{40}", revision) or not all(
            re.fullmatch("[0-9a-f]{64}", pin) for pin in (source_sha256, gate_sha256, example_sha256)):
        raise ValueError("expected a full revision and three lowercase SHA-256 pins")
    if job.is_symlink() or example.is_symlink():
        raise ValueError("linked receipt directory")
    job = job.resolve(strict=True)
    manifest, engine = _release(job, revision, source_sha256, gate_sha256)
    example = example.resolve(strict=True)
    if example.is_relative_to(job) or job.is_relative_to(example):
        raise ValueError("keep the gate and example in separate directories")
    summary = community_input.verify(example, example_sha256)
    # Reject ambiguous JSON objects even when a reader would take the last key.
    receipt = release_receipt._read(example / "receipt.json")
    release_receipt._read(example / "search/summary.json")
    if set(receipt) != {"data", "manifest", "engine", "files"} or not Path(receipt["data"]).is_absolute():
        raise ValueError("unexpected example receipt")
    if summary["manifest"] != manifest:
        raise ValueError("example used a different package manifest")
    if summary["engine"] != engine:
        raise ValueError("example used a different engine")
    return dict(revision=revision, source_sha256=source_sha256,
                gate_sha256=gate_sha256, example_sha256=example_sha256,
                manifest=manifest, engine=engine, sdf=summary["sdf"], poses=len(summary["poses"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("example", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--gate-sha256", required=True)
    parser.add_argument("--example-sha256", required=True)
    try:
        result = verify(**vars(parser.parse_args()))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
