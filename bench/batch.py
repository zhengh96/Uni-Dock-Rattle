"""Concurrent, quality-only CLI jobs. No reruns of failed ligands or timing claims."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess

from bench import run
from bench.corpus import DOCK, SCREENS, unique


def panel(inputs, groups, seeds):
    if (not groups or any(group not in DOCK + SCREENS for group in groups)
            or len(set(groups)) != len(groups)):
        raise ValueError("choose distinct supported groups")
    run.validate_seeds(seeds)
    batches = sorted(p.parent.relative_to(inputs) for p in inputs.rglob("grid.json")
                     if p.relative_to(inputs).parts[0] in groups)
    if {p.parts[0] for p in batches} != set(groups):
        raise ValueError("incomplete group selection")
    for path in batches:
        if any(not (inputs / path / f).is_file() for f in ("ligand.dms", "receptor.dms")):
            raise ValueError(f"missing input in {path}")
    return batches


def _release(root, manifest):
    """Check path ownership before the shared package verifier reads the files."""
    data = manifest.read_bytes()
    info = json.loads(data, object_pairs_hook=unique)
    if not isinstance(info, dict) or not isinstance(info.get("sha256"), dict):
        raise ValueError("invalid release manifest")
    for name in info["sha256"]:
        path = Path(name)
        if not path.parts or path.is_absolute() or ".." in path.parts or str(path) != name:
            raise ValueError(f"invalid release path {name!r}")
        file = root / path
        if file.resolve() != file or not file.is_file():
            raise ValueError(f"linked or missing release file {name}")
    staged = run.package(root)
    if staged["manifest"] != hashlib.sha256(data).hexdigest():
        raise ValueError("release manifest changed during verification")
    return dict(binary=staged["cli"], release=staged)


def identity(root, reference):
    root = root.resolve(strict=True)
    manifest, exe = root / "manifest.json", root / "bin/ud2"
    if manifest.is_symlink() or (root / "bin").is_symlink() or exe.is_symlink():
        raise ValueError("linked manifest or CLI entry")
    if reference is None:
        return _release(root, manifest)
    if manifest.exists() or (root / "libexec/dock").exists() or (root / "ud2/runner.py").exists():
        raise ValueError("cannot label a staged release as the reference")
    if not exe.is_file() or not os.access(exe, os.X_OK):
        raise ValueError("reference CLI must be an executable file")
    with exe.open("rb") as stream:
        if stream.read(4) not in (b"\x7fELF", b"\xcf\xfa\xed\xfe"):
            raise ValueError("expected a native ELF or Mach-O executable")
    if run.digest(exe) != reference:
        raise ValueError("reference CLI digest mismatch")
    return dict(binary=reference, reference=True)


def _check_reference_version(executable, timeout):
    result = subprocess.run([executable, "--version"], capture_output=True, timeout=timeout)
    if result.returncode or result.stdout.splitlines() != [b"UD2 C++ Engine Version: 0.4.8"]:
        raise ValueError("unexpected upstream CLI version")


def study(args):
    inputs = args.inputs.resolve(strict=True)
    root = args.package.resolve(strict=True)
    if any(type(n) is not int or n < 1 for n in (args.jobs, args.timeout)):
        raise ValueError("positive worker count and timeout required")
    batches = panel(inputs, args.groups, args.seeds)
    executable = root / "bin/ud2"
    staged = identity(root, args.reference_sha256)
    if args.reference_sha256 is not None:
        _check_reference_version(executable, args.timeout)
    job = dict(**staged, groups=args.groups, seeds=args.seeds,
               platform=platform.platform(), jobs=args.jobs, timeout=args.timeout,
               runner=run.digest(Path(run.__file__)), batch=run.digest(Path(__file__)),
               systems=list(map(str, batches)))
    fingerprint = run.claim(args.dest, job)

    def verify_study():
        if identity(root, args.reference_sha256) != staged:
            raise ValueError("software changed during the study")
        run.verify_claim(args.dest, fingerprint)

    def launch(item):
        seed, key = item
        work = args.dest / str(seed) / key
        verify_study()
        try:
            result = run.execute(executable, inputs / key, work, seed, args.timeout,
                                 job_digest=fingerprint)
        except (ValueError, FileExistsError) as exc:
            print(seed, key, exc, flush=True)
            return False
        print(seed, key, result["ligands"], result["records"], flush=True)
        return True

    items = [(seed, key) for seed in args.seeds for key in batches]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        failed = sum(not ok for ok in pool.map(launch, items))
    verify_study()
    print(f"{failed} failed of {len(items)} runs", flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(allow_abbrev=False)
    for name in ("package", "inputs", "dest"):
        p.add_argument(name, type=Path)
    p.add_argument("--groups", nargs="+", choices=DOCK + SCREENS, required=True)
    p.add_argument("--seeds", nargs="+", type=int, default=[1234567, 20261219, 77237])
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--reference-sha256", help="require an independently built upstream CLI with this digest")
    p.add_argument("--timeout", type=int, default=3600)
    study(p.parse_args())
