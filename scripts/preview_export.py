"""Inspect, copy or verify a private source selection. Never build or publish it."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import stat
import sys


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import native_identity, preview_build_input as build, preview_source_check as checks
from scripts.stage import HISTORICAL_MODULES, MODULES


PROFILE = "release-programs"
# Only these exact complete exports may replay the earlier Python subset.
LEGACY_ARCHIVED = {
    "4dd4e122267340c59bb41161f76c50e94c2cbf4d": "2df455abbf7bdf5a387c07bd00fdc9ce4d46313d08cd80aa224ee511383da93b",
    "ae0835958e677b277804dc2cc1c791c43c7ca3ba": "6af49c4b782b7e6c1e9882733fc331a3384da4e5dc80f71bab419fdcc12be5dc",
}
# The last pre-loop export already uses the current host inventory.
EXPORT03 = "7ce4ea05f9cd868def0e139c2d9625fb1595d84e"
EXPORT03_PIN = "3625a3011749385dc8eec8c886b4615e685e2fdd71e697e848396415616edef2"
PINNED_SELECTIONS = {
    EXPORT03: EXPORT03_PIN,
    "ddbe1cf3c75736c3d9ef7099064a7e78722a2466": "29292912627e4baea59d563e6ff7051576c3d43a1f01b1b13eb5f4bb70a6c6b9",
}
ARCHIVED = {**LEGACY_ARCHIVED, **PINNED_SELECTIONS}
# Review whole pairs only. Historical exports above need their exact full pin.
# Bind each 26-file release selection to its own smoke-test inventory.
RELEASE_PAIRS = {
    ("f02d6c6e74d830717a70ac052e47bcf2eac9047c134902a25e2ad2eabc7ee6d2",
     "54f55373012b6a95aa99b2a47182f0435afa593fbb3260e9436c925434bcb77e"): checks.RENAMED_FILES,
    ("ce3309611065cb6f9fbebe9ccfaa6dd9d95e276ff3f588d471653fdec0e6a873",
     "54f55373012b6a95aa99b2a47182f0435afa593fbb3260e9436c925434bcb77e"): checks.RELEASE_FILES,
}
REVIEWED_PAIRS = {
    *RELEASE_PAIRS,
    (  # CPU YAML bias names with the ddbe1cf3 signed carry loop
        "9c4ddd42f8439d46f513612607af1a3cf7ab6ebc89de870bf3d7f8361be239bf",
        "54f55373012b6a95aa99b2a47182f0435afa593fbb3260e9436c925434bcb77e",
    ),
    (  # 2e209908, CPU YAML bias names, unchanged native inputs
        "9c4ddd42f8439d46f513612607af1a3cf7ab6ebc89de870bf3d7f8361be239bf",
        "7dd5da015444b210ac1e8f7d8201bb92f8a9cd0b73be9dded52f03c84934f611",
    ),
    (  # ddbe1cf3, verified signed carry loop and the same 22 host files
        "391f194c87438301f8ac530f2b4ee322333af2ec8afeef48a7bc29e5e69909fd",
        "54f55373012b6a95aa99b2a47182f0435afa593fbb3260e9436c925434bcb77e",
    ),
    (  # dd92e7c7, reviewed rotor implementation and explicit output path check
        "391f194c87438301f8ac530f2b4ee322333af2ec8afeef48a7bc29e5e69909fd",
        "7dd5da015444b210ac1e8f7d8201bb92f8a9cd0b73be9dded52f03c84934f611",
    ),
    (  # adff3ebd
        "391f194c87438301f8ac530f2b4ee322333af2ec8afeef48a7bc29e5e69909fd",
        "b0c014a83285a85cb927b2cf566cbc36921881e1661778f6b9571b774b13f83d",
    ),
}
LAUNCHER = "bin/ud2"
# Reviewed root rights files. Any other name or content stops the selection.
RIGHTS = {
    "LICENSE": "a60eea817514531668d7e00765731449fe14d059d3249e0bc93b36de45f759f2",
    "NOTICE": "0064893e5fed24b8e155169b1c82039889311453f63c3a64a2822ebfa43a8bd0",
    "THIRD_PARTY_NOTICES": "875ac1848bb7e427f2386ab71adafc02d563a0cb5afcd2f69f419c6a3906dcd3",
}
HOST_EXTRAS = frozenset({
    LAUNCHER, "pipeline.py", "requirements.txt", "versions.env",
    "examples/tyk2/run.py", "scripts/preview_user.py",
    "tests/test_config.py", "tests/test_stale_outputs.py", "tests/test_publish_batch.py",
})
HOST = MODULES | HOST_EXTRAS
# 改名前固定下来的导出按当时的 22 个宿主文件读取，新选择用当前清单
HISTORICAL_HOST = HISTORICAL_MODULES | HOST_EXTRAS


def archived_host(revision):
    """Return the host inventory a selection of this revision was made with."""
    return HISTORICAL_HOST if revision in ARCHIVED else HOST
# Tripwires for accidental inclusions. Review each candidate separately.
SENSITIVE = re.compile(
    r"/(?:Users|home|root|vepfs|private/var)/|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:github_pat_|gh[pousr]_)[A-Za-z0-9_]{20,}|"
    r"\b(?:api[_-]?key|access[_-]?token|password|secret|token)\b['\"]?\s*[:=]|"
    r"https?://[^/\s]+:[^/\s]+@", re.I,
)


def _screen(files):
    for name, raw in files.items():
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"sensitive or non-text input in {name}") from None
        if any(ord(c) < 32 and c not in "\n\t\r" for c in text) or SENSITIVE.search(text):
            raise ValueError(f"sensitive or non-text input in {name}")


def _host(root, inventory=HOST):
    for package in ("ud2", "unidock_rattle", "unidock_engine"):
        modules = {str(p.relative_to(root)) for p in (root / package).rglob("*.py")}
        if modules != {name for name in inventory if name.startswith(package + "/") and name.endswith(".py")}:
            raise ValueError("review changes in runtime modules")
    data = {}
    for name in sorted(inventory):
        path = root / name
        info = path.lstat()
        executable = info.st_mode & (stat.S_IXUSR if name == LAUNCHER else 0o111)
        if (path.resolve(strict=True) != path or not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1 or bool(executable) != (name == LAUNCHER)):
            raise ValueError(f"unexpected host input at {name}")
        data[name] = path.read_bytes()
    return data


def _canonical(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def _report(source, native, native_manifest, host):
    _screen(native)
    _screen(host)
    versions = host["versions.env"].decode().splitlines()
    if (len(versions) != 2 or not re.fullmatch(r"UNIDOCK_REV=[a-f0-9]{40}", versions[0])
            or versions[1] != "RATTLE_REV=" + build.EXTERNAL["rattle"]):
        raise ValueError("review upstream and toolchain versions")
    record = dict(
        schema="preview-export-v1", source=source, profile=PROFILE,
        native_manifest=sha256(native_manifest).hexdigest(),
        host={name: sha256(raw).hexdigest() for name, raw in host.items()},
        executable="host/" + LAUNCHER,
        external=dict(native=build.EXTERNAL, runtime=host["requirements.txt"].decode().splitlines(),
                      reference=versions[0].split("=")[1], tests=["pytest"],
                      interpreter="Python 3.12 with sqlite3.deserialize"),
        rights=dict(project="pending", attribution="pending", dependencies="pending",
                    examples="pending", redistribution="not authorized"),
    )
    raw = _canonical(record)
    archived = ARCHIVED.get(source["revision"])
    if archived is not None and sha256(raw).hexdigest() != archived:
        raise ValueError("source differs from the archived selection")
    if source["revision"] in LEGACY_ARCHIVED:
        reviewed = checks.LEGACY_FILES
    else:
        pair = sha256(_canonical(record["host"])).hexdigest(), record["native_manifest"]
        if pair not in REVIEWED_PAIRS:
            raise ValueError(f"unreviewed host selection and native manifest pair {pair!r}")
        reviewed = RELEASE_PAIRS.get(pair, checks.FILES)
    if not reviewed.items() <= record["host"].items():
        raise ValueError("review the host smoke test inventory")
    return raw


def _selection(root, revision):
    if root.is_symlink():
        raise ValueError("linked source root")
    root = root.resolve(strict=True)
    source = native_identity.identity(root, toolchain=False)
    if source["revision"] != revision:
        raise ValueError("source revision differs from the requested snapshot")
    for p in root.iterdir():
        if ((p.name in RIGHTS or p.name.lower().startswith(
                ("license", "licence", "copying", "notice", "copyright", "third_party")))
                and (p.is_symlink() or not p.is_file()
                     or sha256(p.read_bytes()).hexdigest() != RIGHTS.get(p.name))):
            raise ValueError("review project rights files before changing the selection")
    native, raw = build._snapshot(root, PROFILE)
    host = _host(root)
    report = _report(source, native, raw, host)
    if native_identity.identity(root, toolchain=False) != source:
        raise ValueError("source changed during selection")
    return report, native, raw, host


def manifest(root, revision):
    return _selection(root, revision)[0]


def _mode(name):
    return 0o700 if name == "host/" + LAUNCHER else 0o600


def _closed(out, names):
    children = {}
    for name in names:
        path = out / name
        while path != out:
            children.setdefault(path.parent, set()).add(path.name)
            path = path.parent
    for directory in sorted(children):
        build._directory(directory, children[directory])
        if stat.S_IMODE(directory.lstat().st_mode) != 0o700:
            raise ValueError("unexpected directory permissions")
    for name in names:
        if stat.S_IMODE((out / name).lstat().st_mode) != _mode(name):
            raise ValueError("unexpected file permissions")


def verify(out, pin):
    if out.is_symlink():
        raise ValueError("linked selection root")
    out = out.resolve(strict=True)
    report = build._read(out / "manifest.json")
    if sha256(report).hexdigest() != pin:
        raise ValueError("selection manifest differs from the reviewed digest")
    source = json.loads(report)["source"]
    if (source.keys() != {"revision", "sha256"} or not re.fullmatch("[a-f0-9]{40}", source["revision"])
            or not re.fullmatch("[a-f0-9]{64}", source["sha256"])):
        raise ValueError("unexpected source identity")
    build._directory(out / "native", {"source", "manifest.json"})
    native, raw = build._snapshot(out / "native/source", PROFILE, closed=True)
    if raw != build._read(out / "native/manifest.json"):
        raise ValueError("native manifest or source changed")
    names = {"manifest.json", "native/manifest.json"}
    names.update("native/source/" + name for name in native)
    inventory = archived_host(source["revision"])
    names.update("host/" + name for name in inventory)
    _closed(out, names)
    if report != _report(source, native, raw, _host(out / "host", inventory)):
        raise ValueError("selection differs from the reviewed manifest")
    return pin


def stage(root, revision, out, pin):
    if out.resolve().is_relative_to(root.resolve()):
        raise ValueError("use a new directory outside the snapshot")
    report, native, raw, host = _selection(root, revision)
    if sha256(report).hexdigest() != pin:
        raise ValueError("review the exact source manifest before staging")
    out.mkdir(mode=0o700)
    files = {"native/manifest.json": raw, "manifest.json": report}
    files.update(("native/source/" + name, data) for name, data in native.items())
    files.update(("host/" + name, data) for name, data in host.items())
    for name, data in files.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        path.chmod(_mode(name))
    for path in out.rglob("*"):
        if path.is_dir():
            path.chmod(0o700)
    return verify(out, pin)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    for name in ("inspect", "stage", "verify"):
        sub = commands.add_parser(name)
        if name != "verify":
            sub.add_argument("root", type=Path)
            sub.add_argument("revision")
        if name != "inspect":
            sub.add_argument("out", type=Path)
            sub.add_argument("manifest_sha256")
    args = parser.parse_args()
    if args.action == "inspect":
        sys.stdout.buffer.write(manifest(args.root, args.revision))
    elif args.action == "stage":
        print(stage(args.root, args.revision, args.out, args.manifest_sha256))
    else:
        print(verify(args.out, args.manifest_sha256))
