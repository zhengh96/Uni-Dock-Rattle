"""Review a private EXPORT04 handoff. Never run the supplied ELF or Python code."""
import argparse
import json
from pathlib import Path
import re
import stat
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.preview_consumer_4dd4 import EXEC, check_tree, encode, read, require, write_tree
from scripts.preview_consumer_rotor import DOCK, METADATA, READER, digest, report_bytes


REVISION = "ddbe1cf3c75736c3d9ef7099064a7e78722a2466"
SOURCE = {"revision": REVISION, "sha256": "4df77ea7ec7bba3c0235f83d6c10e3ceab4c9d2d97c92acdd69579f88c1817ff"}
EXPORT = "29292912627e4baea59d563e6ff7051576c3d43a1f01b1b13eb5f4bb70a6c6b9"
NATIVE = "54f55373012b6a95aa99b2a47182f0435afa593fbb3260e9436c925434bcb77e"
HOST = "aa0b285069d3ce074ab7ed935f4a51eda477b150c1771a9309d4b4a16eee489e"


def selected(root):
    from scripts import preview_export
    from scripts.stage import HISTORICAL_MODULES as MODULES

    preview_export.verify(root, EXPORT)
    raw = read(root / "manifest.json")
    source = json.loads(raw)
    require(digest(raw) == EXPORT and source["source"] == SOURCE and source["native_manifest"] == NATIVE,
            "different selection")
    native = read(root / "native/manifest.json")
    require(digest(native) == NATIVE and len(json.loads(native)["sha256"]) == 50
            and len(source["host"]) == 22, "different input inventory")
    names = MODULES | {"bin/ud2", "versions.env", "requirements.txt", "pipeline.py"}
    contents = {"engine/" + name: read(root / "host" / name) for name in names}
    contents[READER] = read(root / "host" / READER)
    require(digest(encode({k: digest(v) for k, v in contents.items()})) == HOST, "wrong selected host")
    return contents


def external(readback, readback_sha256, receipt, dock):
    saved = read(readback)
    require(digest(saved) == readback_sha256, "wrong independent readback digest")
    info = json.loads(saved)
    hashes = {"compiler", "bazel", "worker", "receipt", "actions", "dock"}
    fixed = dict(schema="preview-readback-v1", revision=REVISION, manifest=NATIVE,
                 qualified=False, programs=8, artifacts=28)
    require(isinstance(info, dict) and info.keys() == hashes | fixed.keys()
            and all(isinstance(info[k], str) and re.fullmatch("[0-9a-f]{64}", info[k]) for k in hashes)
            and all(type(info[k]) is type(v) and info[k] == v for k, v in fixed.items())
            and saved == report_bytes(info) and info["receipt"] == receipt and info["dock"] == dock,
            "different independent evidence")
    return info


def metadata(files):
    runtime = {k.removeprefix("engine/"): v for k, v in files.items()
               if k.startswith("engine/") and k != METADATA}
    require(len(runtime) == 18 and EXEC <= files.keys(), "unexpected runtime inventory")
    return encode(dict(build="rattle", qualified=False, scope="private-preview-ddbe1cf3", sha256=runtime))


def transfer_bytes(files, info):
    require(isinstance(files, dict) and {DOCK, METADATA} <= files.keys(), "missing engine files")
    host = {k: v for k, v in files.items() if k not in (DOCK, METADATA)}
    require(digest(encode(host)) == HOST and files[DOCK] == info["dock"]
            and files[METADATA] == digest(metadata(files)), "mixed host, executable or scope")
    return encode(dict(schema="private-export04-v1", source=SOURCE, export=EXPORT, readback=info,
                       readback_sha256=digest(report_bytes(info)), files=files))


def verify(bundle, pin, *, readback, readback_sha256, receipt, dock):
    require(not bundle.is_symlink() and not readback.resolve().is_relative_to(bundle.resolve()),
            "use separate transfer and independent evidence")
    info = external(readback, readback_sha256, receipt, dock)
    raw = read(bundle / "transfer.json")
    require(digest(raw) == pin, "wrong transfer digest")
    record = json.loads(raw)
    require(isinstance(record, dict) and raw == transfer_bytes(record.get("files"), info),
            "transfer differs from independent evidence")
    files = {**record["files"], "transfer.json": pin}
    check_tree(bundle, files, EXEC)
    for path in (bundle, *bundle.rglob("*")):
        name = str(path.relative_to(bundle))
        expected = 0o600 if name in files and name not in EXEC else 0o700
        require(stat.S_IMODE(path.lstat().st_mode) == expected, "wrong private permissions")
    return record


def reviewed(selection, build, *, compiler, bazel, worker, readback, readback_sha256, receipt, dock):
    from scripts import preview_readback

    contents = selected(selection)
    require(not readback.resolve().is_relative_to(build.resolve()), "use a separate independent report")
    info = external(readback, readback_sha256, receipt, dock)
    # Recheck the closed source set, action graph, ELF files and verdicts.
    replay = preview_readback.readback(build, revision=REVISION, manifest=NATIVE,
                                       compiler=compiler, bazel=bazel, receipt=receipt)
    require(report_bytes(replay) == report_bytes(info) and info["worker"] == worker,
            "build differs from independent evidence")
    contents[DOCK] = read(build / "records/dock")
    require(digest(contents[DOCK]) == dock and read(build / "records/dock.verdict") == contents[DOCK],
            "different executable or verdict")
    files = {name: digest(data) for name, data in contents.items()}
    contents[METADATA] = metadata(files)
    files[METADATA] = digest(contents[METADATA])
    contents["transfer.json"] = transfer_bytes(files, info)
    return contents


def prepare(selection, build, dest, **kwargs):
    for root in (selection, build):
        require(not dest.resolve().is_relative_to(root.resolve()), "use a separate transfer directory")
    contents = reviewed(selection, build, **kwargs)
    pin = digest(contents["transfer.json"])
    write_tree(dest, contents)
    for directory in {p for name in contents for p in Path(name).parents}:
        (dest / directory).chmod(0o700)
    verify(dest, pin, **{k: kwargs[k] for k in ("readback", "readback_sha256", "receipt", "dock")})
    return pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True, dest="action")
    actions.add_parser("preflight").add_argument("selection", type=Path)
    for action in ("audit", "prepare", "verify"):
        cmd = actions.add_parser(action)
        cmd.add_argument("--readback", type=Path, required=True)
        for key in ("readback-sha256", "receipt", "dock"):
            cmd.add_argument("--" + key, required=True)
        if action == "verify":
            cmd.add_argument("bundle", type=Path)
            cmd.add_argument("--transfer", dest="pin", required=True)
        else:
            cmd.add_argument("selection", type=Path)
            cmd.add_argument("build", type=Path)
            for key in ("compiler", "bazel", "worker"):
                cmd.add_argument("--" + key, required=True)
            if action == "prepare":
                cmd.add_argument("dest", type=Path)
    args = vars(parser.parse_args())
    action = args.pop("action")
    if action == "preflight":
        selected(args["selection"])
        print(json.dumps(dict(source=SOURCE, export=EXPORT, native=NATIVE, native_files=50, host_files=22),
                         sort_keys=True))
    elif action == "audit":
        print(digest(reviewed(**args)["transfer.json"]))
    elif action == "prepare":
        print(prepare(**args))
    else:
        print(report_bytes(verify(**args)["readback"]).decode(), end="")


if __name__ == "__main__":
    main()
