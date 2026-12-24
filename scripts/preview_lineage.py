"""Bind a private 4dd4e122 selection to reviewed Git objects and rights groups offline."""
import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_build_input as build
from scripts import preview_export, preview_rights


TREE = "deac8b9267bce3ec77dbfb326190f9c21c90d577"
OBJECTS = "e9e2dbfa97b1bd79b0e898e5497081895596a30ff2f974c888c08444c2e70ba9"
LEDGER = "453a557d9349c7c845c844091a8e515aa22e12aca061557dd19445dcb17ada11"
PROJECTION = "cd0b863d8545133e4936e504fec980f1be73bc3e6998315466403c435b715c31"


def rows(root, files):
    result = {}
    seen = set()
    for name, digest in sorted(files.items()):
        if not name.startswith(("host/", "native/source/")):
            raise ValueError("unknown export section")
        path = name.split("/", 1)[1] if name.startswith("host/") else name.removeprefix("native/source/")
        if path in seen or path != str(Path(path)) or ".." in Path(path).parts or path.startswith("/"):
            raise ValueError("ambiguous original path")
        seen.add(path)
        data = preview_rights.read(root, name)
        if sha256(data).hexdigest() != digest:
            raise ValueError("file differs from selection")
        # Git blob framing and mode, independent of the private copy's access permissions.
        blob = sha1(b"blob %d\0" % len(data) + data).hexdigest()
        mode = "100755" if (root / name).stat().st_mode & 0o100 else "100644"
        result[name] = dict(path=path, mode=mode, blob=blob, sha256=digest, group=preview_rights.group(name))
    return result


def objects(revision, tree, files):
    # Git order for this selection of ASCII paths and regular files.
    entries = sorted(files.values(), key=lambda row: row["path"])
    return (f"{revision}\n{tree}\n" + "".join(
        "{mode} blob {blob}\t{path}\0".format(**row) for row in entries)).encode("ascii")


def projection(host, files):
    return dict(schema="preview-rights-v1", export_sha256=preview_rights.PIN,
                source=host["source"], rights=host["rights"],
                files={name: dict(group=row["group"], sha256=row["sha256"])
                       for name, row in files.items()})


def canonical(info):
    return (json.dumps(info, sort_keys=True, indent=2) + "\n").encode()


def compare(raw, expected):
    if raw != expected:
        raise ValueError("index differs from the canonical reconstruction")


def lineage(root, *, reviewed_objects=None, ledger=None):
    preview_export.verify(root, preview_rights.PIN)
    root = root.resolve(strict=True)
    host = json.loads(build._read(root / "manifest.json"))
    native = json.loads(build._read(root / "native/manifest.json"))
    hashes = {"host/" + name: token for name, token in host["host"].items()}
    hashes.update(("native/source/" + name, token) for name, token in native["sha256"].items())
    files = rows(root, hashes)
    listing = objects(host["source"]["revision"], TREE, files)
    if len(files) != 71 or sha256(listing).hexdigest() != OBJECTS:
        raise ValueError("different reviewed revision, tree or Git entries")
    if reviewed_objects is not None:
        compare(build._read(reviewed_objects), listing)
    rights = projection(host, files)
    if sha256(json.dumps(rights, sort_keys=True).encode()).hexdigest() != PROJECTION:
        raise ValueError("different review groups or rights")
    if ledger is not None:
        raw = build._read(ledger)
        if sha256(raw).hexdigest() != LEDGER:
            raise ValueError("changed rights record")
        archived = json.loads(raw)
        if rights != {key: archived[key] for key in rights}:
            raise ValueError("wrong rights projection")
    return canonical(dict(schema="preview-lineage-v1", source=host["source"], tree=TREE, files=files,
                          export_sha256=preview_rights.PIN, objects_sha256=OBJECTS, ledger_sha256=LEDGER,
                          projection_sha256=PROJECTION, rights=host["rights"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--reviewed-objects", type=Path)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--check", type=Path, help="require the exact external index and print its SHA-256")
    args = parser.parse_args()
    result = lineage(args.root, reviewed_objects=args.reviewed_objects, ledger=args.ledger)
    if args.check is None:
        sys.stdout.buffer.write(result)
    else:
        compare(build._read(args.check), result)
        print(sha256(result).hexdigest())
