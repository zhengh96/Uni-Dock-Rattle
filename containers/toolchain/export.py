"""Create a minimal offline context from a verified Rattle build and separately approved AnTT."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import tomllib

from containers.toolchain import checker
from scripts import native_identity


REVISION = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
INVENTORIES = {
    "4215484eac29d29b5894eae9de0b77c035b684dda4b95a0a1e1a2f0fe964d1cd",
    "e3e063ccfa37835c4947184a8970992b4ee4e125cea432ab60cc21c198fd2057",
}
RATTLE = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
COMPILERS = ("rattle/build/stage4/rattle", "rattle/build/stage5/rattle", "rattle/build/rattle")
CHECKER = "rattle/build/cargo/release/antt"
NOTICES = "3d2d0dd53c10b85df777b27e202d9394f5c92930d7f9578dabfe04b65a707fe3"
LEGAL = re.compile(r"^(LICENSE|NOTICE|COPYING|UNLICENSE|COPYRIGHT|AUTHORS)")


def notices(archive):
    """Read Git-exported notice blobs. Never unpack archive paths onto the host."""
    files = {}
    with tarfile.open(archive, "r:") as tar:
        for entry in tar:
            if entry.isdir():
                continue
            if (entry.issym() and entry.name == "antt/third_party/cubical/src/Agda/LICENSE"
                    and entry.linkname == "../../../agda/LICENSE"):
                continue  # The referenced antt/third_party/agda/LICENSE is in the inventory.
            if not entry.isfile() or entry.name in files or not LEGAL.match(Path(entry.name).name):
                raise ValueError("unexpected notice member")
            files[entry.name] = tar.extractfile(entry).read()
    inventory = {name: sha256(data).hexdigest() for name, data in files.items()}
    if sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest() != NOTICES:
        raise ValueError("wrong notice inventory")
    return {"notices/upstream/"+name: data for name, data in files.items()}


def check_stages(source, pin):
    if native_identity.verify_bootstrap(source) != pin:
        raise ValueError("bootstrap compiler differs from the independent pin")
    records = [(source/name).stat() for name in COMPILERS]
    if len({(s.st_dev, s.st_ino) for s in records}) != len(COMPILERS):
        raise ValueError("aliased bootstrap outputs")


def screen(data, roots):
    prefixes = [b"/home/", b"/Users/", b"/root/", b"/mnt/", b"/private/", b"/tmp/",
                b"/scratch/", b"/Volumes/", b"/workspace/", b"/.cargo/", b"/.rustup/"]
    if any(prefix in data for prefix in prefixes + [os.fsencode(p) for p in roots]):
        raise ValueError("embedded local path, rebuild with a clean prefix")


def binary(path, digest, roots):
    if path.is_symlink() or not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("expected a regular executable")
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("executable digest mismatch")
    screen(data, roots)
    if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\x3e\x00":
        raise ValueError("expected an x86_64 Linux ELF")
    desc = subprocess.check_output(["readelf", "-Wld", path], env=dict(os.environ, LC_ALL="C"))
    if any(tag in desc for tag in (b"INTERP", b"(NEEDED)", b"(RPATH)", b"(RUNPATH)")):
        raise ValueError("unexpected dynamic runtime dependency")
    return data


def _crate_notices(lock, archives):
    packages = tomllib.loads(lock.decode())["package"]
    with tempfile.TemporaryDirectory() as tmp:
        vendor = Path(tmp)/"vendor"
        checker.vendor(archives, vendor, [p for p in packages if "source" in p])
        return {"notices/crates/"+str(p.relative_to(vendor)): p.read_bytes()
                for p in vendor.rglob("*") if p.is_file() and LEGAL.match(p.name)}


def export(source, archives, upstream, antt, pin, dest):
    if not re.fullmatch("[0-9a-f]{64}", pin) or pin == RATTLE:
        raise ValueError("expected a separate checker pin")
    source = source.resolve(strict=True)
    if dest.resolve().is_relative_to(source):
        raise ValueError("create the context outside the toolchain")
    identity = native_identity.identity(source, toolchain=True)
    if identity["revision"] != REVISION or identity["sha256"] not in INVENTORIES:
        raise ValueError("unreviewed Rattle snapshot")
    check_stages(source, RATTLE)
    docs = notices(upstream)
    lock = (source/"antt/Cargo.lock").read_bytes()
    if sha256(lock).hexdigest() != checker.LOCK:
        raise ValueError("unexpected crate inventory")
    docs.update(_crate_notices(lock, archives))
    docs["notices/antt-Cargo.lock"] = lock
    docs["origin.json"] = (json.dumps(dict(source=identity, compiler=RATTLE, checker=pin,
                                           notices=NOTICES, scope="internal-evaluation"),
                                      sort_keys=True)+"\n").encode()
    local = [source, antt.parent.resolve(), archives.resolve()]
    tool = binary(antt, pin, local)
    dest.mkdir(mode=0o700)
    sums = {}

    def include(path, body, mode):
        info = tarfile.TarInfo(path)
        info.mode = mode
        info.size = len(body)
        tar.addfile(info, BytesIO(body))
        sums[path] = sha256(body).hexdigest()

    with tarfile.open(dest/"payload.tar", "x:") as tar:
        for name in COMPILERS:
            include(name, binary(source/name, RATTLE, local), 0o555)
        include(CHECKER, tool, 0o555)
        for name in sorted(docs):
            screen(docs[name], local)
            include(name, docs[name], 0o444)
        receipt = "".join(f"{sums[n]}  {n}\n" for n in sorted(sums)).encode()
        include("SHA256SUMS", receipt, 0o444)
    (dest/"Dockerfile").write_bytes(Path(__file__).with_name("Dockerfile").read_bytes())
    return sums["SHA256SUMS"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "archives", "notices", "checker", "dest"):
        cli.add_argument(key, type=Path)
    cli.add_argument("--checker-sha256", required=True)
    a = cli.parse_args()
    print(export(a.source, a.archives, a.notices, a.checker, a.checker_sha256, a.dest))
