"""Prepare a local TYK2 example or recheck its two outputs without starting the engine."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import zipfile

import yaml

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from examples.tyk2 import run as demo


REVISION = "bd2c5a876ac95e2047f53b2faf5c34325614fa6e"
FIXTURE = Path("unidock/unidock_engine/test/data/ff_minimize/tyk2")
SDF = "out/ligand_ejm42_enriched_1.sdf"
LIMIT = 2 * 1024 * 1024  # Both pinned fixture files are smaller than 2 MiB.


def _archive(source):
    # Never extract a tree or use archive names as destination paths.
    prefixes = ("", f"unidock-agent-{REVISION}/")
    wanted = {top + str(FIXTURE / name): (top, name) for top in prefixes for name in demo.INPUTS}
    selected = {}
    roots = set()
    zipped = zipfile.is_zipfile(source)
    with (zipfile.ZipFile(source) if zipped else tarfile.open(source, "r|*")) as archive:
        for item in archive.infolist() if zipped else archive:
            key = item.filename if zipped else item.name
            if key not in wanted:
                continue
            top, name = wanted[key]
            roots.add(top)
            if zipped:
                regular = stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                size = item.file_size
            else:
                regular, size = item.isreg(), item.size
            if name in selected or len(roots) != 1 or not regular or not 0 < size <= LIMIT:
                raise ValueError(f"ambiguous or invalid TYK2 archive member {key}")
            with (archive.open(item) if zipped else archive.extractfile(item)) as stream:
                selected[name] = stream.read(LIMIT + 1)
    return selected


def _snapshot(source):
    if source.is_symlink():
        raise ValueError("expected a local directory or regular archive")
    source = source.resolve(strict=True)
    if source.is_file():
        return _archive(source)
    directory = source / FIXTURE if (source / FIXTURE).is_dir() else source
    result = {}
    for name in demo.INPUTS:
        path = directory / name
        if path.resolve() != path or not path.is_file() or path.stat().st_size > LIMIT:
            raise ValueError(f"missing or invalid TYK2 input {name}")
        result[name] = path.read_bytes()
    return result


def _yaml(data):
    return yaml.safe_dump(demo.config(data), sort_keys=False).encode()


def prepare(source, dest):
    files = _snapshot(source)
    if {name: sha256(blob).hexdigest() for name, blob in files.items()} != demo.INPUTS:
        raise ValueError(f"expected both TYK2 files from {REVISION}")
    dest.mkdir(mode=0o700)
    (dest / "data").mkdir()
    for name, blob in files.items():
        (dest / "data" / name).write_bytes(blob)
    (dest / "input.yaml").write_bytes(_yaml(Path("data")))


def _inventory(dest, *, sealed):
    names = {"data/" + name for name in demo.INPUTS} | {"input.yaml", "search/summary.json"}
    for n in (1, 2):
        names.update(f"search/run-{n}/{p}" for p in ("input.yaml", "console.log", "ud.log", SDF))
    found = set()
    for path in dest.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("linked or special example artifact")
        if path.is_file():
            found.add(str(path.relative_to(dest)))
    if found != names | ({"receipt.json"} if sealed else set()):
        raise ValueError("incomplete example or unexpected files")
    return {name: demo.digest(dest / name) for name in sorted(names)}


def _inspect(dest, receipt):
    if (dest / "input.yaml").read_bytes() != _yaml(Path("data")):
        raise ValueError("changed portable input")
    ligand = demo.check_inputs(dest / "data")
    # Only compare the original absolute paths as text. Never open them on replay.
    expected_yaml = _yaml(Path(receipt["data"]))
    for n in (1, 2):
        folder = dest / "search" / f"run-{n}"
        if (folder / "input.yaml").read_bytes() != expected_yaml:
            raise ValueError("different search configuration")
        poses = demo.read_sdf(folder / SDF, *ligand)
        expected = dict(engine=receipt["engine"], manifest=receipt["manifest"], inputs=demo.INPUTS,
                        rdkit=demo.rdBase.rdkitVersion, sdf=demo.digest(folder / SDF), poses=poses)
        summary = json.loads((dest / "search/summary.json").read_bytes())
        if json.dumps(expected, sort_keys=True, allow_nan=False) != json.dumps(summary, sort_keys=True):
            raise ValueError("TYK2 example summary disagrees with the saved search")
    return summary


def run(package, source, dest, pin):
    package = package.resolve()
    if dest.resolve().is_relative_to(package):
        raise ValueError("keep the example outside the package")
    prepare(source, dest)
    dest = dest.resolve()
    data = dest / "data"
    subprocess.run([sys.executable, "-I", "-B", demo.__file__, str(package), str(data),
                    str(dest / "search"), "--manifest-sha256", pin], check=True)
    receipt = dict(data=str(data), manifest=pin, engine=demo.check_release(package, pin),
                   files=_inventory(dest, sealed=False))
    _inspect(dest, receipt)
    path = dest / "receipt.json"
    with path.open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write("\n")
    return demo.digest(path)


def verify(dest, pin):
    dest = dest.resolve(strict=True)
    files = _inventory(dest, sealed=True)
    data = (dest / "receipt.json").read_bytes()
    if sha256(data).hexdigest() != pin:
        raise ValueError("receipt differs from saved SHA-256")
    receipt = json.loads(data)
    if files != receipt["files"]:
        raise ValueError("changed TYK2 example files")
    return _inspect(dest, receipt)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    start = commands.add_parser("run")
    start.add_argument("package", type=Path)
    start.add_argument("--manifest-sha256", required=True)
    for parser in (start, commands.add_parser("prepare")):
        parser.add_argument("source", type=Path)
        parser.add_argument("dest", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("dest", type=Path)
    check.add_argument("receipt_sha256")
    args = cli.parse_args()
    try:
        if args.command == "run":
            print(run(args.package, args.source, args.dest, args.manifest_sha256))
        elif args.command == "prepare":
            prepare(args.source, args.dest)
        else:
            print(json.dumps(verify(args.dest, args.receipt_sha256), indent=2))
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
