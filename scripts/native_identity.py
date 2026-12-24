"""Check a native build input tree against Git or an externally pinned Git inventory."""

import argparse
import hashlib
import io
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile


def _git(root, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "--no-replace-objects", "-C", root, *args])


def _revision(text):
    if not re.fullmatch(r"[0-9a-f]{40}\n?", text):
        raise ValueError("expected a lowercase 40-digit commit")
    return text.rstrip("\n")


def _digest(revision, toolchain, records):
    role = b"toolchain" if toolchain else b"project"
    result = hashlib.sha256(b"native-source-v1\0" + role + b"\0" + revision.encode() + b"\0")
    for record in records:
        result.update(record)
    return result.hexdigest()


def _committed(root):
    if not (root / ".git").exists():
        raise ValueError("pin generation requires a Git checkout")
    revision = _revision(_git(root, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii"))
    return revision, _git(root, "ls-tree", "-rz", "--full-tree", revision)


def _archived(root, revision, listing):
    """Select the records that git archive actually exports, unchanged from their blobs."""
    exported = {}
    with tarfile.open(fileobj=io.BytesIO(_git(root, "archive", "--format=tar", revision)), mode="r:") as tar:
        for member in tar:
            if member.isdir():
                continue
            name = os.fsencode(member.name)
            if member.issym():
                mode, data = b"120000", os.fsencode(member.linkname)
            elif member.isfile():
                mode = b"100755" if member.mode & stat.S_IXUSR else b"100644"
                data = tar.extractfile(member).read()
            else:
                raise ValueError(f"unsupported archive member {member.name}")
            if name in exported:
                raise ValueError(f"duplicate archive member {member.name}")
            exported[name] = (mode, data)
    marker = exported.pop(b".revision", None)
    if marker is not None and marker != (b"100644", revision.encode() + b"\n"):
        raise ValueError("archive .revision does not name the archived commit")
    rows = []
    for row in listing.split(b"\0"):
        if not row:
            continue
        name = row.split(b"\t", 1)[1]
        if name == b".revision" or name not in exported:
            continue
        mode, data = exported.pop(name)
        oid = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest().encode()
        if row != mode + b" blob " + oid + b"\t" + name:
            raise ValueError(f"archive changes {os.fsdecode(name)}")
        rows.append(row + b"\0")
    if exported:
        raise ValueError(f"archive adds files outside the commit: {sorted(exported)}")
    return rows


def _deployed(listing):
    """Apply the fixed historical export selection to trusted Git records only."""
    for row in listing.split(b"\0"):
        if not row:
            continue
        name = row.split(b"\t", 1)[1]
        if (name in (b"LICENSE", b"NOTICE") or
                name.startswith((b"antt/", b"rattle/", b"x86-model/")) and
                not name.startswith(b"antt/mathlib/")):
            yield row + b"\0"


def _record(entry, name):
    """Reproduce the pinned repositories' Git blob format, including link text."""
    info = entry.stat(follow_symlinks=False)
    if stat.S_ISLNK(info.st_mode):
        data = os.fsencode(os.readlink(entry.path))
        mode = b"120000"
        oid = hashlib.sha1(b"blob %d\0" % len(data) + data)
    elif stat.S_ISREG(info.st_mode):
        mode = b"100755" if info.st_mode & stat.S_IXUSR else b"100644"
        oid = hashlib.sha1(b"blob %d\0" % info.st_size)
        with open(entry.path, "rb") as stream:
            hashlib.file_digest(stream, lambda: oid)
    else:
        raise ValueError(f"unsupported source file {entry.path}")
    return mode + b" blob " + oid.hexdigest().encode() + b"\t" + name + b"\0"


def _inventory(root, toolchain, checkout):
    # Only prune known output locations. Rattle has *source* under
    # rattle/compiler/backend/build, and its MODULE.bazel.lock is tracked.
    outputs = ({"rattle/build", "antt/target", "x86-model/.lake"} if toolchain
               else {"build", "runs", ".venv", ".pytest_cache"})
    bazel = "rattle/" if toolchain else ""
    records = {}

    def walk(directory, prefix):
        with os.scandir(directory) as entries:
            for entry in entries:
                key = prefix + entry.name
                if key == (".git" if checkout else ".revision"):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if key not in outputs:
                        walk(entry.path, key + "/")
                    continue
                if entry.is_symlink():
                    if prefix == bazel and entry.name.startswith("bazel-"):
                        continue
                    if not Path(entry.path).resolve().is_relative_to(root):
                        raise ValueError(f"link escapes the source tree: {key}")
                elif ((prefix.endswith("__pycache__/") and key.endswith(".pyc"))
                      or (not toolchain and key == "MODULE.bazel.lock")):
                    continue
                name = os.fsencode(key)
                records[name] = _record(entry, name)

    walk(root, "")
    return (records[name] for name in sorted(records))


def identity(root: Path, *, toolchain: bool) -> dict:
    """Match actual file bytes to HEAD or to a separately supplied inventory digest."""
    root = root.resolve(strict=True)
    variable = "RATTLE_SOURCE_SHA256" if toolchain else "UNIDOCK_SOURCE_SHA256"
    supplied = os.environ.get(variable) or None
    checkout = (root / ".git").exists()
    if checkout:
        revision, listing = _committed(root)
        expected = _digest(revision, toolchain, [listing])
        _git(root, "diff-index", "--cached", "--quiet", revision, "--")
        if (supplied is not None and supplied != expected
                and not (toolchain and supplied == _digest(revision, True, _deployed(listing)))
                and not (not toolchain and supplied == _digest(revision, False,
                                                                _archived(root, revision, listing)))):
            raise ValueError(f"{variable} disagrees with HEAD")
    else:
        marker = root / ".revision"
        if marker.is_symlink() or not marker.is_file():
            raise ValueError("missing .revision in exported source")
        revision = _revision(marker.read_bytes().decode("ascii"))
        if not supplied or not re.fullmatch(r"[0-9a-f]{64}", supplied):
            raise ValueError(f"exported source requires independent {variable}")
        expected = supplied
    actual = _digest(revision, toolchain, _inventory(root, toolchain, checkout))
    if actual != expected:
        raise ValueError(f"changed or untracked files under {root}, expected {expected}, got {actual}")
    return {"revision": revision, "sha256": actual}


def verify_bootstrap(root: Path) -> str:
    """Check the installed compiler and the two final executable outputs of bootstrap.sh."""
    build = root.resolve(strict=True) / "rattle/build"
    hashes = set()
    for name in ("stage4/rattle", "stage5/rattle", "rattle"):
        path = build / name
        if (not path.is_file() or path.resolve() != path or not os.access(path, os.X_OK)
                or not path.stat().st_size):
            raise ValueError(f"missing or invalid bootstrap executable {path}")
        with path.open("rb") as stream:
            hashes.add(hashlib.file_digest(stream, "sha256").hexdigest())
    if len(hashes) != 1:
        raise ValueError("bootstrap compiler differs from stage4 or stage5")
    return hashes.pop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--toolchain", action="store_true")
    parser.add_argument("--git-pin", action="store_true", help="print the pin from trusted Git objects only")
    parser.add_argument("--deployed-toolchain", action="store_true",
                        help="derive the historical toolchain export pin from Git")
    parser.add_argument("--archive", action="store_true",
                        help="derive the pin of this commit's git archive export from Git")
    parser.add_argument("--expect-revision", help="require this exact source revision")
    parser.add_argument("--bootstrap", action="store_true", help="check the installed compiler and stages")
    args = parser.parse_args()
    if args.bootstrap and (not args.toolchain or args.git_pin):
        parser.error("--bootstrap requires --toolchain and a source check")
    if args.git_pin:
        if args.archive and (args.toolchain or args.deployed_toolchain):
            parser.error("--archive applies to the project only")
        revision, listing = _committed(args.root)
        rows = (_deployed(listing) if args.deployed_toolchain
                else _archived(args.root, revision, listing) if args.archive else [listing])
        sha = _digest(revision, args.toolchain or args.deployed_toolchain, rows)
    elif args.deployed_toolchain or args.archive:
        parser.error("--deployed-toolchain and --archive require --git-pin")
    else:
        source = identity(args.root, toolchain=args.toolchain)
        revision, sha = source["revision"], source["sha256"]
    if args.expect_revision is not None and revision != args.expect_revision:
        raise ValueError(f"expected revision {args.expect_revision}, found {revision}")
    print(sha)
    if args.bootstrap:
        print(verify_bootstrap(args.root), " rattle/build/rattle")
