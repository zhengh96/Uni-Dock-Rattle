"""Install reviewed prebuilt compilers and a checker without running bootstrap."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from containers.toolchain import checker, export
from scripts import native_identity


_TOOLS = (*export.COMPILERS, export.CHECKER)
_TRANSFER = ("SHA256SUMS", "origin.json", *_TOOLS)
# The 43 crate notices from the reviewed export, independent of the rebuilt checker.
_CRATE_NOTICES = "dd467bd0aba92c90cd537203f0732f72f996d2cefd8fa890c3e808193565e2f4"
_RECEIVE = r"""
set -euo pipefail
cd /opt/toolchain
test "$(id -u):$(id -g)" = 65534:65534
test ! -e /dev/nvidiactl
grep -Eq '^NoNewPrivs:[[:space:]]+1$' /proc/self/status
grep -Eq '^CapEff:[[:space:]]+0+$' /proc/self/status
grep -Eq "^Cpus_allowed_list:[[:space:]]+$1$" /proc/self/status
grep -Eq '^[^ ]+ / [^ ]+ ro,' /proc/self/mounts
test "$(ls -A /sys/class/net)" = lo
printf '%s  SHA256SUMS\n' "$2" | sha256sum --quiet -c -
find . ! -type d ! -type f -print > /tmp/special
test ! -s /tmp/special
sha256sum --quiet --strict -c SHA256SUMS
export LC_ALL=C
find . -type f ! -path ./SHA256SUMS -printf '%P\n' | sort > /tmp/actual
cut -c67- SHA256SUMS > /tmp/expected
test "$(sha256sum < /tmp/actual)" = "$(sha256sum < /tmp/expected)"
for tool in stage4/rattle stage5/rattle rattle; do
    printf '%s  rattle/build/%s\n' "$3" "$tool" | sha256sum --quiet -c -
done
printf '%s  rattle/build/cargo/release/antt\n' "$4" | sha256sum --quiet -c -
./rattle/build/cargo/release/antt --version > /tmp/version
test -s /tmp/version
./rattle/build/rattle --help > /tmp/usage
test -s /tmp/usage
shift 4
exec tar --format=ustar --blocking-factor=1 -cf - -- "$@"
"""


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _source(root):
    build = root/"rattle/build"
    _require((root/"rattle").resolve(strict=True) == root/"rattle", "linked destination")
    if build.exists() or build.is_symlink():
        raise FileExistsError("rattle/build exists, use a fresh checkout")
    identity = native_identity.identity(root, toolchain=True)
    _require(identity["revision"] == export.REVISION and identity["sha256"] in export.INVENTORIES,
             "unreviewed source")
    return identity


def _metadata(raw, origin, sums, pin):
    _require(hashlib.sha256(raw).hexdigest() == sums, "wrong checksum list")
    expected = {name: export.RATTLE for name in export.COMPILERS}
    expected[export.CHECKER] = pin
    expected["origin.json"] = hashlib.sha256(origin).hexdigest()
    expected["notices/antt-Cargo.lock"] = checker.LOCK
    notices = {"upstream": {}, "crates": {}}
    for row in raw.decode().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", row)
        _require(match, "invalid checksum entry")
        digest, name = match.groups()
        if name in expected:
            continue
        group = re.fullmatch(r"notices/(upstream|crates)/(.+)", name)
        _require(group, "unexpected payload")
        notices[group[1]][group[2]] = digest
        expected[name] = digest
    for group, inventory in (("upstream", export.NOTICES), ("crates", _CRATE_NOTICES)):
        actual = hashlib.sha256(json.dumps(notices[group], sort_keys=True).encode()).hexdigest()
        _require(actual == inventory, "wrong notice inventory")
    canonical = "".join(f"{expected[n]}  {n}\n" for n in sorted(expected)).encode()
    _require(raw == canonical, "missing, repeated or mismatched payload")
    for inventory in export.INVENTORIES:
        producer = dict(revision=export.REVISION, sha256=inventory)
        info = dict(source=producer, compiler=export.RATTLE, checker=pin,
                    notices=export.NOTICES, scope="internal-evaluation")
        if origin == (json.dumps(info, sort_keys=True)+"\n").encode():
            return producer
    raise ValueError("unapproved origin")


def _receive(stream, stage, sums, pin):
    """Write only the four expected paths. Require the exact GNU tar block layout."""
    stream.seek(0)
    end = 0
    with tarfile.open(fileobj=stream, mode="r:") as tar:
        for name in _TRANSFER:
            item = tar.next()
            mode = 0o555 if name in _TOOLS else 0o444
            _require(item and item.name == name and item.type == tarfile.REGTYPE
                     and not item.linkname and not item.issparse() and item.mode == mode
                     and item.offset == end and item.offset_data == end+512
                     and 0 < item.size <= (2**28 if name in _TOOLS else 2**20),
                     "unexpected transfer member")
            end = item.offset_data + item.size
            pad = -end % 512
            with tar.extractfile(item) as data:
                if name == "SHA256SUMS":
                    raw = data.read()
                elif name == "origin.json":
                    producer = _metadata(raw, data.read(), sums, pin)
                else:
                    path = stage/name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("xb") as dest:
                        shutil.copyfileobj(data, dest)
                    path.chmod(mode)
            stream.seek(end)
            _require(stream.read(pad) == bytes(pad), "invalid transfer padding")
            end += pad
    stream.seek(end)
    _require(stream.read(1025) == bytes(1024), "unexpected transfer tail")
    export.check_stages(stage, export.RATTLE)
    with (stage/export.CHECKER).open("rb") as file:
        _require(hashlib.file_digest(file, "sha256").hexdigest() == pin, "wrong checker")
    _require(os.access(stage/export.CHECKER, os.X_OK), "non-executable checker")
    return producer


def install(root, image, sums, pin, cpu=None):
    _require(re.fullmatch("sha256:[0-9a-f]{64}", image) and pin != export.RATTLE and
             all(re.fullmatch("[0-9a-f]{64}", s) for s in (sums, pin)), "invalid image or pins")
    allowed = os.sched_getaffinity(0)
    if cpu is None:
        cpu = min(allowed)
    _require(type(cpu) is int and cpu in allowed, "select one CPU in the current affinity")
    root = Path(os.path.abspath(root))
    source = _source(root)
    cmd = ["docker", "--host=unix:///var/run/docker.sock", "run", "--rm", "--pull=never",
           "--network=none", f"--cpuset-cpus={cpu}", "--user", "65534:65534", "--read-only",
           "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=64",
           "--tmpfs", "/tmp:rw,nosuid,nodev,size=768m", "--entrypoint=/usr/bin/nice",
           image, "-n", "19", "/bin/bash", "-c", _RECEIVE, "_",
           str(cpu), sums, export.RATTLE, pin, *_TRANSFER]
    with tempfile.TemporaryDirectory(dir=root/"rattle") as directory:
        stage = Path(directory)
        with tempfile.TemporaryFile(dir=stage) as stream:
            subprocess.run(cmd, stdout=stream, check=True)
            producer = _receive(stream, stage, sums, pin)
        build = root/"rattle/build"
        build.mkdir(mode=0o700)
        (stage/"rattle/build").replace(build)
    return dict(image=image, sums=sums, source=source, producer=producer,
                compiler=export.RATTLE, checker=pin, cpu=cpu, mode="prebuilt-reuse")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--image", required=True)
    cli.add_argument("--sums", required=True)
    cli.add_argument("--checker-sha256", required=True)
    cli.add_argument("--root", type=Path, default=Path("../toolchain"))
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args(argv)
    try:
        result = install(args.root, args.image, args.sums, args.checker_sha256, args.cpu)
    except (ValueError, OSError, tarfile.TarError, subprocess.CalledProcessError) as exc:
        if isinstance(exc, subprocess.CalledProcessError):
            cli.error(f"external check failed with exit {exc.returncode}")
        cli.error(str(exc))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
