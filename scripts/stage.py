"""Stage an isolated CPU distribution and hash each transitive project file."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "ud2/__init__.py", "ud2/batching.py", "ud2/cli.py", "ud2/config.py",
    "ud2/dms.py", "ud2/forcefield.py", "ud2/output.py", "ud2/protocol.py", "ud2/runner.py",
    "unidock_rattle/__init__.py", "unidock_rattle/api/__init__.py",
    "unidock_rattle/api/python/__init__.py", "unidock_rattle/api/python/pipeline.py",
    "unidock_engine/__init__.py", "unidock_engine/api/__init__.py",
    "unidock_engine/api/python/__init__.py", "unidock_engine/api/python/pipeline.py",
}
# Host modules of the archived preview exports, before the unidock_rattle rename.
# Readers of those historical selections compare against this frozen list.
HISTORICAL_MODULES = frozenset({
    "ud2/__init__.py", "ud2/batching.py", "ud2/cli.py", "ud2/config.py",
    "ud2/dms.py", "ud2/forcefield.py", "ud2/output.py", "ud2/protocol.py", "ud2/runner.py",
    "unidock_engine/__init__.py", "unidock_engine/api/__init__.py",
    "unidock_engine/api/python/__init__.py", "unidock_engine/api/python/pipeline.py",
})
RIGHTS = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES")


def _host_files():
    """Require a reviewed file list even for a local development checkout."""
    found = {str(p.relative_to(ROOT)) for folder in ("ud2", "unidock_rattle", "unidock_engine")
             for p in (ROOT / folder).rglob("*.py")}
    if found != MODULES:
        raise ValueError(f"unexpected host module inventory: {sorted(found ^ MODULES)}")
    files = sorted(MODULES | {"bin/ud2", "pipeline.py", "versions.env", "requirements.txt"})
    for name in files:
        path = ROOT / name
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"missing or linked host input: {name}")
    if not os.access(ROOT / "bin/ud2", os.X_OK):
        raise ValueError("host launcher must be executable")
    return files


def _rights_files():
    """The package and both runtime images carry the license and attribution texts."""
    for name in RIGHTS:
        path = ROOT / name
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"missing or linked rights file: {name}")
    return list(RIGHTS)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage(target, *, development=False):
    if not development:
        raise ValueError("use python -m scripts.native_pair --release for a verified build")
    _package(target, ROOT / "build/dev_search", None)


def stage_verified(target, captured, verdict):
    """Internal publishing step. The native driver supplies the checked action digest."""
    if not isinstance(verdict, str) or len(verdict) != 64:
        raise ValueError("missing Rattle verdict")
    _package(target, captured, verdict)


def _package(target, source, verdict):
    if not source.is_file() or not os.access(source, os.X_OK):
        raise FileNotFoundError(f"build the numeric executable first: {source}")
    target = target.absolute()
    if target.exists():
        raise FileExistsError(target)
    host = _host_files() + _rights_files()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        package = Path(temp) / "engine"
        (package / "libexec").mkdir(parents=True)
        shutil.copy2(source, package / "libexec/dock")
        for name in host:
            dest = package / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, dest)
        manifest = dict(build="rustc-development" if verdict is None else "rattle",
                        sha256={str(p.relative_to(package)): sha(p)
                                for p in sorted(package.rglob("*")) if p.is_file()})
        if verdict is not None and manifest["sha256"]["libexec/dock"] != verdict:
            raise ValueError("staged docking executable differs from the Rattle verdict")
        (package / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        package.rename(target)
    print(sha(target / "manifest.json"), target / "manifest.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    parser.add_argument("--development", action="store_true", help="stage only the rustc test harness")
    args = parser.parse_args()
    stage(args.target, development=args.development)
