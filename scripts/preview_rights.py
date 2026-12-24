"""Inventory the private UDR-EXPORT01 selection without approving distribution."""
import argparse
from base64 import urlsafe_b64encode
import csv
from email.parser import BytesHeaderParser
from hashlib import sha256
import json
from pathlib import Path
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_export


PIN = "2df455abbf7bdf5a387c07bd00fdc9ce4d46313d08cd80aa224ee511383da93b"
UPSTREAM = {
    "LICENSE": "4887ac7a7e3df1a48dccd45bd81e40d929def3841a1c16766d245aaf3fc10cd9",
    "unidock/unidock_engine/NOTICE": "eb6771e24b0282ebfa641a773422336a9f30e550e53bb86deac84ac475d3653b",
    "unidock/unidock_processing/cnn_rescore/weights/NOTICE":
        "dabe61dd9ba37d0ad218ae4c937083bd228e0b674c1d49622dac44aa22e5ea86",
}
RATTLE = {
    "LICENSE": "a60eea817514531668d7e00765731449fe14d059d3249e0bc93b36de45f759f2",
    "NOTICE": "e6699580b60364a323427dfd10c4d63876ae3bf20819d0369d8484189d345cb9",
    "rattle/NOTICE": "cb7789405272fbf8af199c51da3dd8bf8fee80e107834f4bcc8420b09cc766f3",
    "rattle/MODULE.bazel": "3a0aa74d3aebc43908b6ce079e8110bbd97dda94850a49afda685dd328b68e84",
}
# Observed rehearsal environment. Do not resolve or install packages here.
INSTALLED = {"rdkit": "2026.9.3", "pyyaml": "6.0.5", "numpy": "2.5.5",
             "pillow": "13.0.0", "pytest": "9.2.0"}


def group(name):
    if name == "native/source/MODULE.bazel":
        return "rattle-config"
    if name.startswith("native/source/"):
        if name.endswith(("/BUILD.bazel", "/.bazelversion")):
            return "build"
        if name.endswith(".antt"):
            return "contracts"
        if name.endswith(("/main.rt", "/driver.rs")):
            return "entrypoints"
        if name.endswith((".rt", ".rs")):
            return "model"
    if name in ("host/examples/tyk2/run.py", "host/scripts/preview_user.py"):
        return "example"
    if name.startswith("host/tests/") and name.endswith(".py"):
        return "synthetic-tests"
    if name in ("host/versions.env", "host/requirements.txt"):
        return "pins"
    if name.startswith("host/") and name[5:] in preview_export.HOST:
        return "compatibility"
    raise ValueError("unclassified source input")


def read(root, name):
    path = root / name
    if (Path(name).is_absolute() or ".." in Path(name).parts
            or path.resolve(strict=True) != path or not path.is_file()):
        raise ValueError("expected a regular file inside a trusted tree")
    return path.read_bytes()


def pinned(root, expected):
    for name, pin in expected.items():
        if sha256(read(root, name)).hexdigest() != pin:
            raise ValueError(f"reference input changed at {name}")
    return expected


def package(site, name, version):
    info = f"{name}-{version}.dist-info"
    raw = read(site, info + "/RECORD")
    texts, fonts, bundled, seen = {}, {}, [], set()
    metadata = None
    for rel, digest, size in csv.reader(raw.decode().splitlines(), strict=True):
        if rel in seen:
            raise ValueError("duplicate installed record")
        seen.add(rel)
        if rel.startswith(name + ".libs/") and ".so" in rel:
            bundled.append(rel)
        header = rel == info + "/METADATA"
        filename = Path(rel).name.lower()
        font = filename.endswith((".ttf", ".otf"))
        text = filename == "ofl.txt" or any(s in filename for s in ("license", "notice", "copying"))
        if not (header or font or text):
            continue
        data = read(site, rel)
        actual = sha256(data)
        encoded = urlsafe_b64encode(actual.digest()).decode().rstrip("=")
        if digest != "sha256=" + encoded or size != str(len(data)):
            raise ValueError("installed metadata or license differs from RECORD")
        if header:
            metadata = BytesHeaderParser().parsebytes(data)
        elif font:
            fonts[rel] = actual.hexdigest()
        else:
            texts[rel] = actual.hexdigest()
    if (not texts or metadata is None or metadata.get("Name", "").lower() != name
            or metadata["Version"] != version):
        raise ValueError("missing license files or unexpected installed version")
    return dict(version=version, record_sha256=sha256(raw).hexdigest(),
                label=metadata["License-Expression"] or metadata["License"],
                texts=texts, fonts=fonts, bundled_names=sorted(bundled))


def inventory(root, upstream, rattle, site):
    preview_export.verify(root, PIN)
    host = json.loads(read(root, "manifest.json"))
    native = json.loads(read(root, "native/manifest.json"))
    files = {}
    for prefix, inputs in (("host/", host["host"]), ("native/source/", native["sha256"])):
        for name, digest in inputs.items():
            files[prefix + name] = dict(group=group(prefix + name), sha256=digest)
    if len(files) != 71:
        raise ValueError("expected the UDR-EXPORT01 inventory")
    references = dict(upstream=pinned(upstream, UPSTREAM), rattle=pinned(rattle, RATTLE))
    # Exact line equality is evidence for review. It cannot establish authorship.
    lines = read(rattle, "rattle/MODULE.bazel").splitlines()
    candidate = read(root, "native/source/MODULE.bazel").splitlines()
    overlap = [[i, lines.index(line) + 1] for i, line in enumerate(candidate, 1)
               if line.strip() and line in lines]
    return dict(schema="preview-rights-v1", export_sha256=PIN, source=host["source"],
                rights=host["rights"], files=files, references=references, external=host["external"],
                module_line_pairs=overlap,
                observed={name: package(site, name, version) for name, version in INSTALLED.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("selection", "upstream", "rattle", "site"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    if args.selection.is_symlink():
        parser.error("use the original private selection")
    result = inventory(args.selection.resolve(strict=True), args.upstream.resolve(strict=True),
                       args.rattle.resolve(strict=True), args.site.resolve(strict=True))
    print(json.dumps(result, sort_keys=True, indent=2))
