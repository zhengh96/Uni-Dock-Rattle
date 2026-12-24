# /// script
# dependencies = ["packaging==26.4"]
# ///
"""Read the authenticated 4dd4e122 transfer and separate runtime wheels offline."""
import argparse
from base64 import urlsafe_b64encode
import csv
from email.parser import BytesHeaderParser
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import stat
import sys
from zipfile import ZipFile

from packaging.markers import UndefinedEnvironmentName
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_consumer_4dd4 as consumer
from scripts.preview_consumer_4dd4 import require

TRANSFER = "dc68183ca90a0952e3b1e6bdabecd66b29b8a0d478561b97c7104ce3dc490a92"
WHEELS = "2ec241690b83654e95fdedc82823566007f3f9e3a9aad472d83b7914ecc74ca9"
RIGHTS = "453a557d9349c7c845c844091a8e515aa22e12aca061557dd19445dcb17ada11"
PYTHON = "3.12.2"
# No recorded kernel version. Leave unknown marker fields absent.
TARGET = dict(implementation_name="cpython", implementation_version=PYTHON,
              platform_python_implementation="CPython", platform_machine="x86_64",
              os_name="posix", sys_platform="linux", platform_system="Linux",
              python_full_version=PYTHON, python_version="3.12", extra="")


def active(lines):
    for line in lines:
        req = Requirement(line)
        try:
            if req.marker is not None and not req.marker.evaluate_prepared(TARGET):
                continue
        except UndefinedEnvironmentName as exc:
            raise ValueError("requirement uses an unrecorded target field") from exc
        require(not req.extras and not req.url, "unsupported runtime requirement")
        yield canonicalize_name(req.name), req.specifier


def closure(roots, wheels):
    """The sealed set uses plain direct pins, with no selected extras."""
    pending = list(active(roots))
    direct = sorted(name for name, _ in pending)
    seen = set()
    while pending:
        name, spec = pending.pop()
        require(name in wheels and spec.contains(wheels[name]["version"]),
                "unsatisfied runtime requirement")
        if name not in seen:
            seen.add(name)
            pending.extend(active(wheels[name]["requires"]))
    require(seen == wheels.keys(), "unused runtime wheel")
    return direct


def safe(name):
    path = PurePosixPath(name)
    require(name and "\\" not in name and not path.is_absolute() and path.parts
            and ".." not in path.parts and str(path) == name, "unexpected wheel path")
    return name


def members(z, record):
    """The pinned wheels have no external signatures and use SHA-256 throughout."""
    entries = {}
    for entry in z.infolist():
        key = safe(entry.filename.removesuffix("/") if entry.is_dir() else entry.filename)
        kind = stat.S_IFMT(entry.external_attr >> 16)
        require(key not in entries and kind in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG),
                "duplicate or special wheel member")
        entries[key] = entry
    files = {key for key, entry in entries.items() if not entry.is_dir()}
    require(record in files, "missing RECORD")
    rows = {}
    for key, digest, size in csv.reader(StringIO(z.read(record).decode()), strict=True):
        require(key not in rows, "duplicate RECORD entry")
        rows[key] = digest, size
    require(rows.keys() == files and rows[record] == ("", ""), "incomplete RECORD")
    for key in sorted(files):
        data = z.read(entries[key])
        token = sha256(data)
        encoded = urlsafe_b64encode(token.digest()).decode().rstrip("=")
        require(key == record or rows[key] == ("sha256=" + encoded, str(len(data))),
                "payload differs from RECORD")
        yield key, data, token.hexdigest()


def inspect(raw, name, version, pin):
    """Never extract, import or execute package contents."""
    require(sha256(raw).hexdigest() == pin, "wheel pin mismatch")
    info = f"{name}-{version}.dist-info/"
    record = info + "RECORD"
    metadata = None
    texts, fonts, elf, archives, compressed, digests = {}, {}, {}, {}, {}, {}
    with ZipFile(BytesIO(raw)) as z:
        for key, data, digest in members(z, record):
            digests[key] = digest
            if key == info + "METADATA":
                metadata = BytesHeaderParser().parsebytes(data)
            filename = PurePosixPath(key).name.lower()
            if (key.startswith(info + "licenses/") or filename == "ofl.txt"
                    or any(x in filename for x in ("license", "licence", "notice", "copying", "copyright"))):
                require(data.strip(), "empty license material")
                texts[key] = digest
            if filename.endswith((".ttf", ".otf")):
                fonts[key] = digest
            if data.startswith(b"\x7fELF"):
                elf[key] = digest
            elif data.startswith(b"!<arch>\n"):
                archives[key] = digest
            elif data.startswith((b"\x1f\x8b", b"PK\x03\x04")):
                compressed[key] = digest
    require(metadata is not None and not metadata.defects
            and metadata.get_all("Metadata-Version") == ["2.4"]
            and len(metadata.get_all("Name", [])) == 1 and canonicalize_name(metadata["Name"]) == name
            and metadata.get_all("Version") == [version], "metadata identity mismatch")
    declared = [info + "licenses/" + safe(x) for x in metadata.get_all("License-File", [])]
    require(declared and len(set(declared)) == len(declared) and set(declared) <= texts.keys(),
            "missing or duplicate declared license")
    python = metadata.get("Requires-Python")
    require(python is None or SpecifierSet(python).contains(PYTHON), "incompatible Python requirement")
    requires = metadata.get_all("Requires-Dist", [])
    return dict(version=version, wheel_sha256=pin, files=len(digests), record_sha256=digests[record],
                python=python, requires=requires, dependencies=sorted(k for k, _ in active(requires)),
                label=metadata["License-Expression"] or metadata["License"], declared=sorted(declared),
                texts=texts, fonts=fonts, elf=elf, archives=archives, compressed=compressed)


def check_observed(wheel, observed, name):
    for field in ("version", "label", "texts", "fonts"):
        require(wheel[field] == observed[field], "installed rights evidence differs")
    names = [x for x in wheel["elf"] if x.startswith(name + ".libs/")]
    require(sorted(names) == observed["bundled_names"], "different bundled library inventory")


def pinned(path, digest):
    raw = consumer.read(path)
    require(sha256(raw).hexdigest() == digest, "changed inventory input")
    return raw


def inventory(bundle, wheel_list, rights):
    record = consumer.transfer(bundle, TRANSFER)
    reviewed = json.loads(pinned(rights, RIGHTS))
    roots = consumer.read(bundle / "engine/requirements.txt").decode().splitlines()
    require(roots == reviewed["external"]["runtime"] and record["export"] == reviewed["export_sha256"],
            "different runtime requirements or selection")
    wheels = {}
    paths = set()
    directory = wheel_list.parent / "wheels"
    require(not directory.is_symlink() and directory.is_dir(), "expected wheels directory")
    for line in pinned(wheel_list, WHEELS).decode().splitlines():
        pin, path = line.split("  ", 1)
        rel = Path(safe(path))
        require(rel.parent == Path("wheels"), "unexpected wheel directory")
        name, version, _, _ = parse_wheel_filename(rel.name)
        require(name not in wheels and consumer.RUNTIME.get(name) == str(version), "unexpected package")
        paths.add(rel.name)
        wheels[name] = inspect(consumer.read(directory / rel.name), name, str(version), pin)
        check_observed(wheels[name], reviewed["observed"][name], name)
    require(wheels.keys() == consumer.RUNTIME.keys() and paths == {p.name for p in directory.iterdir()},
            "incomplete or additional installation inputs")
    return dict(schema="preview-inventory-v1", transfer=TRANSFER, rights=RIGHTS, wheel_list=WHEELS,
                redistribution="not authorized", requirements=roots, direct=closure(roots, wheels),
                python=PYTHON, wheels=wheels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("bundle", "wheel_list", "rights"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(inventory(args.bundle, args.wheel_list, args.rights), indent=2, sort_keys=True))
