"""Inventory one private source snapshot without building or approving distribution."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from packaging.utils import canonicalize_name, parse_wheel_filename

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_export as export, preview_rights


REVISION = "ce5c65c60f7e9da7be53ae761aba4f13f2b19b90"
SOURCE_MAP = "ae64d555c2a1bb254a04f09a43069aef189bd91886e4df7af6203563acc4bb91"
SELECTION = "2a1a0c8c64892264a879073c7eec51f18a0c64710dce078510406d6b6d4d8c45"
BEFORE = "5e6077ba17b39aebd730786397c53628dbba744fc004758897397dc4d57f0cdb"
INSTALLED = "d7389967a818d419f770fc5581d77b7dde6a74b85351b82a18b1f6bd2743e076"
INDEX = "847590ee7c95193794837ef0d65bcd608c7f8ff771034dc19b770395e532e40a"
ROOTS = {
    "README.md", "bench/requirements.txt", "scripts/bootstrap.sh",
    "scripts/preview_first_check.py", "scripts/native_pair.py", "scripts/first_runtime.py",
    "scripts/example_input.py", "scripts/example_replay.py",
    "examples/portable/run.py", "examples/portable/check.py",
    "docs/preview-first-check.md", "docs/first-runtime.md", "docs/preview-portable.md",
    "docs/example-input.md", "docs/example-replay.md",
}
MACHINE = re.compile(r"/(?:Users|home|root|vepfs|private/var)/", re.I)
DATA = {".sdf", ".pdb", ".cif", ".mol2", ".dms", ".pdbqt", ".sd", ".rd3"}


def pinned(path, digest):
    if path.resolve(strict=True) != path.absolute() or not path.is_file():
        raise ValueError("expected a regular record")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("record digest mismatch")
    return raw


def map_digest(files):
    hashes = {name: sha256(raw).hexdigest() for name, raw in files.items()}
    return sha256(export._canonical(hashes)).hexdigest()


def packages(installed, names, direct):
    rows = installed.decode().splitlines()
    observed = {canonicalize_name(k): v for k, v in (line.split("==") for line in rows)}
    wheels = [parse_wheel_filename(name) for name in names]
    if (len(observed) != len(rows) or len(wheels) != len(rows)
            or {name: str(v) for name, v, *_ in wheels} != observed):
        raise ValueError("package records disagree")
    for pin in direct:
        name, version = pin.split("==")
        if observed.get(canonicalize_name(name)) != version:
            raise ValueError("missing or changed direct requirement")
    return observed


def follow(files, roots):
    """Trace local Python imports statically, including branches and cycles."""
    pending, seen = set(roots), set()
    while pending:
        name = pending.pop()
        seen.add(name)
        if not name.endswith(".py"):
            continue
        for node in ast.walk(ast.parse(files[name])):
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = name.split("/")[:-node.level] if node.level else []
                prefix = ".".join(base + ([node.module] if node.module else []))
                modules = [prefix] + [prefix + "." + a.name for a in node.names]
            else:
                continue
            for module in modules:
                parts = module.split(".")
                paths = {"/".join(parts) + ".py"}
                paths.update("/".join(parts[:i]) + "/__init__.py" for i in range(1, len(parts) + 1))
                pending.update(paths.intersection(files) - seen)
    return seen


def triage(files, selected, supplement):
    if selected & supplement or not (selected | supplement) <= files.keys():
        raise ValueError("invalid scope")
    groups = {key: Counter(files=0) for key in ("selected", "supplement", "excluded")}
    for name, raw in files.items():
        counts = groups["selected" if name in selected else
                        "supplement" if name in supplement else "excluded"]
        counts["files"] += 1
        text = raw.decode(errors="surrogateescape")
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\udc80-\udcff]", text):
            counts["non_text"] += 1
        if Path(name).suffix.lower() in DATA:
            counts["data_suffix"] += 1
        if MACHINE.search(text):
            counts["machine_path"] += 1
        if export.SENSITIVE.search(MACHINE.sub("/", text)):
            counts["review_pattern"] += 1
        if re.search(r"(?i)\b[a-z0-9-]+-rattle-internal\b", text):
            counts["internal_reference"] += 1
    return groups


def inventory(root, before, installed, wheelhouse):
    check = json.loads(pinned(before, BEFORE))
    freeze = pinned(installed, INSTALLED)
    if wheelhouse.resolve(strict=True) != wheelhouse.absolute():
        raise ValueError("unexpected wheel directory")
    names = sorted(p.name for p in wheelhouse.iterdir())
    if sha256("".join(name + "\n" for name in names).encode()).hexdigest() != INDEX:
        raise ValueError("changed wheel index")

    if (root.resolve(strict=True) != root.absolute() or (root / ".git").exists()
            or (root / ".revision").is_symlink()):
        raise ValueError("use a standalone archive")
    report, native, manifest, host = export._selection(root, REVISION)
    if (sha256(report).hexdigest() != SELECTION or check["project"] != json.loads(report)["source"]
            or check["native_manifest"] != sha256(manifest).hexdigest()
            or check["toolchain"]["revision"] != export.build.EXTERNAL["rattle"]):
        raise ValueError("different source or receipt")

    files = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("unexpected source entry")
        if path.is_file() and path != root / ".revision":
            files[path.relative_to(root).as_posix()] = path.read_bytes()
    if map_digest(files) != SOURCE_MAP:
        raise ValueError("unexpected archive contents")
    selected = {n: preview_rights.group("native/source/" + n) for n in native}
    selected.update({n: preview_rights.group("host/" + n) for n in host})
    supplement = follow(files, ROOTS) - selected.keys()
    direct = files["requirements.txt"].decode().splitlines()
    build = files["bench/requirements.txt"].decode().splitlines()
    direct.extend(pin for pin in build if pin != "-r ../requirements.txt")
    return dict(schema="firstcold-rights-v1", redistribution="blocked",
                project=check["project"], toolchain=check["toolchain"],
                pins=dict(selection=SELECTION, archive=SOURCE_MAP,
                          before=BEFORE, installed=INSTALLED, index=INDEX),
                selected={n: dict(group=g, sha256=sha256(files[n]).hexdigest())
                          for n, g in selected.items()},
                supplement={n: sha256(files[n]).hexdigest() for n in supplement},
                counts=triage(files, selected.keys(), supplement),
                requested=direct, installed=packages(freeze, names, direct))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "before", "installed", "wheelhouse"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args(argv)
    try:
        result = inventory(args.source, args.before, args.installed, args.wheelhouse)
    except (ValueError, OSError, KeyError, SyntaxError):
        print("Private inventory refused. Check snapshot and input pins.", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
