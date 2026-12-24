"""Read the FIRSTCOLD01 offline wheels in memory. No installation or release."""
import argparse
from email.parser import BytesHeaderParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import sys
from zipfile import BadZipFile, ZipFile

from packaging.specifiers import SpecifierSet
from packaging.tags import parse_tag
from packaging.utils import canonicalize_name, parse_wheel_filename

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import firstcold_rights as rights, preview_inventory as inv
from scripts.preview_consumer_4dd4 import require


ROOT = Path(__file__).resolve().parents[1]
INPUTS = "3ef004b38ab84015bb440d4049d01fe70ab33ef08e929308061daa3b0ef8a25e"
DEPENDENCIES = "ae49312e70176387e1c43357e6215412b674e8e13d5a224582a6c5288f4dc6da"
RUNTIME = "29f707345e3907c3b0fa2cb5daa4e60f582208032711e41f964809488776b77d"
BUILD = "26b713837a24616fcd236e0db5b8530d7a422e6769dfb767dbae389ebe309f03"


def manifest(raw, names):
    pins = {}
    for row in raw.decode().splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  wheelhouse/([^/]+\.whl)", row)
        require(match and match[2] not in pins, "unexpected wheel manifest")
        pins[inv.safe(match[2])] = match[1]
    require(pins.keys() == names, "wheel directory differs from manifest")
    return pins


def inspect(raw, filename, pin):
    require(sha256(raw).hexdigest() == pin, "wheel pin mismatch")
    name, version, _, tags = parse_wheel_filename(filename)
    info = f"{name}-{version}.dist-info/"
    meta, wheel, record = (info + item for item in ("METADATA", "WHEEL", "RECORD"))
    digests, headers = {}, {}
    texts, elf, archives, fonts, compressed = {}, {}, {}, {}, {}
    with ZipFile(BytesIO(raw)) as z:
        for key, data, digest in inv.members(z, record):
            digests[key] = digest
            if key in (meta, wheel):
                headers[key] = BytesHeaderParser().parsebytes(data)
            base = PurePosixPath(key).name.lower()
            if (key.startswith(info + "licenses/") or base == "ofl.txt"
                    or re.search("licen[cs]e|notice|copying|copyright|third[-_]party", base)):
                require(data.strip(), "empty notice material")
                texts[key] = digest
            if data.startswith(b"\x7fELF"):
                elf[key] = digest
            elif data.startswith(b"!<arch>\n"):
                archives[key] = digest
            elif data.startswith((b"\x1f\x8b", b"PK\x03\x04")):
                compressed[key] = digest
            if base.endswith((".ttf", ".otf")):
                fonts[key] = digest

    require(meta in headers and wheel in headers, "missing wheel headers")
    m, w = headers[meta], headers[wheel]
    mv = m["Metadata-Version"]
    require(not m.defects and not w.defects and mv in ("2.1", "2.4", "2.5")
            and m.get_all("Metadata-Version") == [mv]
            and len(m.get_all("Name", [])) == 1 and canonicalize_name(m["Name"]) == name
            and m.get_all("Version") == [str(version)]
            and w.get_all("Wheel-Version") == ["1.0"]
            and {tag for t in w.get_all("Tag", []) for tag in parse_tag(t)} == tags,
            "wheel identity mismatch")
    prefix = info if mv == "2.1" else info + "licenses/"
    declared = [prefix + inv.safe(p) for p in m.get_all("License-File", [])]
    require(len(set(declared)) == len(declared) and set(declared) <= texts.keys(),
            "duplicate or missing declared license")
    python = m.get("Requires-Python")
    require(python is None or SpecifierSet(python).contains(inv.PYTHON), "incompatible Python")
    requires = m.get_all("Requires-Dist", [])
    review = []
    if not declared:
        review.append("no-license-file-header")
    if not m["License-Expression"]:
        review.append("no-license-expression")
    if texts.keys() - set(declared):
        review.append("additional-notice-candidates")
    return dict(version=str(version), wheel_sha256=pin, files=len(digests),
                metadata_sha256=digests[meta], record_sha256=digests[record],
                wheel_header_sha256=digests[wheel], metadata_version=mv,
                license_expression=m["License-Expression"], legacy_license=m["License"],
                declared=sorted(declared), texts=texts, review=review, requires=requires,
                dependencies=sorted(k for k, _ in inv.active(requires)),
                elf=elf, archives=archives, fonts=fonts, compressed=compressed)


def inventory(root):
    inputs = rights.pinned(root/"log/inputs.sha256", INPUTS).decode().splitlines()
    for key, digest in (("dependencies.sha256", DEPENDENCIES), ("before.json", rights.BEFORE),
                        ("installed.txt", rights.INSTALLED)):
        require(f"{digest}  log/{key}" in inputs, "mismatched first-build inputs")
    directory = root/"wheelhouse"
    require(directory.resolve(strict=True) == directory.absolute(), "expected original directory")
    names = sorted(path.name for path in directory.iterdir())
    require(sha256("".join(n + "\n" for n in names).encode()).hexdigest() == rights.INDEX,
            "different first-build index")
    pins = manifest(rights.pinned(root/"log/dependencies.sha256", DEPENDENCIES), set(names))
    wheels = {}
    for filename, pin in pins.items():
        name = parse_wheel_filename(filename)[0]
        require(name not in wheels, "duplicate distribution")
        wheels[name] = inspect(rights.pinned(directory/filename, pin), filename, pin)
    runtime = rights.pinned(ROOT/"requirements.txt", RUNTIME).decode().splitlines()
    build = rights.pinned(ROOT/"bench/requirements.txt", BUILD).decode().splitlines()
    direct = inv.closure(runtime + [p for p in build if p != "-r ../requirements.txt"], wheels)
    needed = set()
    queue = [n for n, _ in inv.active(runtime)]
    while queue:
        name = queue.pop()
        if name not in needed:
            needed.add(name)
            queue.extend(wheels[name]["dependencies"])
    return dict(schema="firstcold-wheels-v1", redistribution="blocked", revision=rights.REVISION,
                inputs=INPUTS, dependencies=DEPENDENCIES, index=rights.INDEX, python=inv.PYTHON,
                direct=direct, runtime=sorted(needed), wheels=wheels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    try:
        report = inventory(args.root)
    except (ValueError, OSError, KeyError, BadZipFile):
        sys.exit("Private wheel inventory refused. Check pins and archive consistency.")
    print(json.dumps(report, indent=2, sort_keys=True))
