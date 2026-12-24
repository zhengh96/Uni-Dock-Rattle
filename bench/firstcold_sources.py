"""Independent Python source inventories for a reviewed tree and an experiment checkout."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import stat
import subprocess
import tarfile


DIRECTORIES = ("bench", "scripts")
AUTHORIZATION = "firstcold-paired-authorization-v2"


def reviewed(root, commit):
    """Read a Git export by full commit ID without consulting worktree file contents."""
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("full reviewed commit ID required")

    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", root, *args])

    if git("cat-file", "-t", commit) != b"commit\n":
        raise ValueError("expected a commit")
    raw = git("archive", "--format=tar", commit, "--", *DIRECTORIES)
    files = {}
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        for item in archive:
            if item.isdir():
                continue
            if not item.isfile():
                raise ValueError("unexpected source archive member")
            if item.name.endswith(".py"):
                files[item.name] = sha256(archive.extractfile(item).read()).hexdigest()
    return files


def installed(root):
    """Walk both trees without relying on a hand-maintained list of imports."""
    files = {}

    def visit(folder):
        if not stat.S_ISDIR(folder.lstat().st_mode):
            raise ValueError("expected a physical source directory")
        for path in folder.iterdir():
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                visit(path)
            elif not stat.S_ISREG(info.st_mode):
                raise ValueError("unexpected source entry")
            elif path.name.endswith(".py"):
                files[path.relative_to(root).as_posix()] = sha256(path.read_bytes()).hexdigest()

    for name in DIRECTORIES:
        visit(root / name)
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    args = parser.parse_args()
    print(json.dumps(reviewed(Path.cwd(), args.commit), sort_keys=True))
