"""Export one private offline CPU runtime context. Never install, run or publish it."""
import argparse
from hashlib import sha256
from pathlib import Path

from packaging.utils import parse_wheel_filename

from bench.coverage_samples import _JSON, _executable_segments
from scripts import firstcold_rights, firstcold_wheels as wheels, preview_export, preview_inventory, stage
from scripts.preview_consumer_4dd4 import RUNTIME, check_tree, encode, read, require


PROGRAMS = {"bin/ud2", "libexec/dock"}
HOST = stage.MODULES | set(stage.RIGHTS) | {"bin/ud2", "pipeline.py", "requirements.txt", "versions.env"}


def _pinned(path, digest):
    raw = read(path)
    require(sha256(raw).hexdigest() == digest, "wrong input digest")
    return raw


def _package(package, pin):
    raw = _pinned(package/"manifest.json", pin)
    manifest = _JSON.decode(raw.decode())
    files = manifest.get("sha256") if isinstance(manifest, dict) else None
    require(isinstance(files, dict) and files.keys() == HOST | PROGRAMS
            and files["requirements.txt"] == wheels.RUNTIME
            and raw == encode(dict(build="rattle", sha256=files)), "unexpected package manifest")
    check_tree(package, {**files, "manifest.json": pin}, PROGRAMS)
    host = {k: _pinned(package/k, files[k]) for k in HOST}
    preview_export._screen(host)
    dock = _pinned(package/"libexec/dock", files["libexec/dock"])
    _executable_segments(dock)
    require(not firstcold_rights.MACHINE.search(dock.decode("latin-1")), "host path in executable")
    return {**host, "libexec/dock": dock, "manifest.json": raw}


def _dependencies(wheelhouse, pin, requirements):
    index = wheelhouse.parent/"log/dependencies.sha256"
    require(index.resolve(strict=True) == index and pin == wheels.DEPENDENCIES,
            "expected the pinned offline wheel manifest")
    pins = wheels.manifest(_pinned(index, pin), {p.name for p in wheelhouse.iterdir()})
    check_tree(wheelhouse, pins, set())
    selected, metadata = {}, {}
    for filename, digest in pins.items():
        name, version, _, _ = parse_wheel_filename(filename)
        if name in RUNTIME:
            require(name not in metadata and str(version) == RUNTIME[name], "wrong runtime wheel")
            raw = _pinned(wheelhouse/filename, digest)
            metadata[name] = wheels.inspect(raw, filename, digest)
            selected["wheelhouse/"+filename] = raw
    require(metadata.keys() == RUNTIME.keys(), "incomplete wheel closure")
    preview_inventory.closure(requirements.decode().splitlines(), metadata)
    lock = "".join(f"{name}=={item['version']} --hash=sha256:{item['wheel_sha256']}\n"
                   for name, item in sorted(metadata.items()))
    return {**selected, "requirements.lock": lock.encode()}


def export(package, wheelhouse, dest, *, manifest_sha256, wheel_manifest_sha256):
    """The two supplied digests must come from independent, previously reviewed records."""
    package, wheelhouse, dest = (p.absolute() for p in (package, wheelhouse, dest))
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    require(dest.parent.resolve(strict=True) == dest.parent, "expected a physical output parent")
    for root in (package, wheelhouse):
        require(root.resolve(strict=True) == root and root.is_dir() and not dest.is_relative_to(root),
                "expected separate physical directories")
    require(not dest.is_relative_to(wheelhouse.parent/"log"), "keep logs separate")

    files = _package(package, manifest_sha256)
    data = {"package/"+k: v for k, v in files.items()}
    data.update(_dependencies(wheelhouse, wheel_manifest_sha256, files["requirements.txt"]))
    hashes = {k: sha256(v).hexdigest() for k, v in sorted(data.items())}
    data["SHA256SUMS"] = "".join(f"{h}  {k}\n" for k, h in hashes.items()).encode()
    digest = sha256(data["SHA256SUMS"]).hexdigest()

    # Keep the root private until the complete exported tree has been checked.
    dest.mkdir(mode=0o700)
    executables = {"package/"+p for p in PROGRAMS}
    for name, raw in data.items():
        path = dest/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(raw)
        path.chmod(0o755 if name in executables else 0o644)
    check_tree(dest, {**hashes, "SHA256SUMS": digest}, executables)
    for path in dest.rglob("*"):
        if path.is_dir():
            path.chmod(0o755)
    dest.chmod(0o755)
    return digest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("package", "wheelhouse", "dest"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--wheel-manifest-sha256", required=True)
    args = parser.parse_args(argv)
    print(export(**vars(args)))


if __name__ == "__main__":
    main()
