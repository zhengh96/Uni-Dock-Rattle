"""Rebuild the independent AnTT CLI offline, outside a reviewed Rattle tree."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tomllib


TARGET = "x86_64-unknown-linux-musl"
RUSTC = "d453bdd8f092d099bc336f0bda4163f809ad18e0"
# This second lock is the output of upstream build_antt with its allocator patch.
LOCK = "c8c347f6a3fadb2ff47ae90d5407c86db8d345a13157a2f02df9d7765ea49447"
PATCHED = "fc73453fcb83f51d5066b6ced31e85325e1c9143e88e56f10bc6bbd23f792404"


def vendor(archives, dest, packages):
    """Build a disposable Cargo directory source, trusting only locked archive bytes."""
    dest.mkdir()
    for package in packages:
        folder = f"{package['name']}-{package['version']}"
        raw = (archives/(folder+".crate")).read_bytes()
        if sha256(raw).hexdigest() != package["checksum"]:
            raise ValueError(f"archive checksum mismatch for {folder}")
        root = dest/folder
        root.mkdir()
        files = {}
        with tarfile.open(fileobj=BytesIO(raw), mode="r:gz") as tar:
            for entry in tar:
                if not entry.isfile() or not entry.name.startswith(folder+"/"):
                    raise ValueError("unexpected crate member")
                name = entry.name[len(folder)+1:]
                if (set(name.split("/")) & {"", ".", ".."} or name in files
                        or name == ".cargo-checksum.json"):
                    raise ValueError("unsafe or duplicate crate member")
                data = tar.extractfile(entry).read()
                path = root/name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(data)
                files[name] = sha256(data).hexdigest()
        metadata = dict(files=files, package=package["checksum"])
        (root/".cargo-checksum.json").write_text(json.dumps(metadata, sort_keys=True))


def build(source, archives, work):
    """Run after verifying the source inventory. No writes to source or registry."""
    source = source.resolve(strict=True)
    work = work.resolve()
    if work.is_relative_to(source) or any(c.isspace() for c in str(work)):
        raise ValueError("use a fresh work path without whitespace outside the source")
    lock = (source/"antt/Cargo.lock").read_bytes()
    patched = (source/"rattle/build/cargo/antt/Cargo.lock").read_bytes()
    if sha256(lock).hexdigest() != LOCK or sha256(patched).hexdigest() != PATCHED:
        raise ValueError("unreviewed upstream or patched lock")
    work.mkdir()
    env = dict(PATH=os.environ["PATH"], HOME=str(work), CARGO_HOME=str(work/"cargo"),
               CARGO_TARGET_DIR=str(work/"target"), CARGO_NET_OFFLINE="true", LC_ALL="C",
               CARGO_BUILD_JOBS="1", RAYON_NUM_THREADS="1", TMPDIR=str(work))
    version = subprocess.check_output(["rustc", "-Vv"], env=env, cwd=work, text=True)
    if "commit-hash: "+RUSTC not in version.splitlines():
        raise ValueError("wrong Rust toolchain")
    packages = tomllib.loads(lock.decode())["package"]
    vendor(archives, work/"vendor", [p for p in packages if "source" in p])
    for name in ("Cargo.lock", "Cargo.toml", "crates", "kernels", "tools/agda2antt"):
        src, dst = source/"antt"/name, work/"antt"/name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copyfile(src, dst)
    allocator = work/"allocator"
    image = source/"rattle/bootstrap/image"
    shutil.copytree(image/"for-antt", allocator)
    # for-antt/lib.rs imports both modules from the parent directory.
    for module in ("allocator.rs", "memory.rs"):
        shutil.copyfile(image/module, work/module)
    wrapper = work/"for-musl.sh"
    shutil.copy(source/"rattle/bootstrap/for-musl.sh", wrapper)
    lockfile = work/"Cargo.lock"
    lockfile.write_bytes(patched)
    env.update(RUSTC_WRAPPER=str(wrapper),
               RUSTFLAGS="-Cllvm-args=-opt-disable=ipsccp,argpromotion -Cllvm-args=-opt-bisect-verbose=false "
                         f"--remap-path-prefix={work}=/build")
    subprocess.run(["cargo", "build", "--frozen", "--release", "--package", "antt",
                    "--target", TARGET, "--config", f"resolver.lockfile-path='{lockfile}'",
                    "--config", f"patch.crates-io.mimalloc.path='{allocator}'",
                    "--config", "source.crates-io.replace-with='locked'",
                    "--config", f"source.locked.directory='{work/'vendor'}'"],
                   env=env, cwd=work/"antt", check=True)
    binary = work/"target"/TARGET/"release/antt"
    print(sha256(binary.read_bytes()).hexdigest(), " antt")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "archives", "work"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    build(args.source, args.archives, args.work)
