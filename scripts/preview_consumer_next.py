"""Prepare or verify a private EXPORT03 transfer without running its contents."""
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


REVISION = "7ce4ea05f9cd868def0e139c2d9625fb1595d84e"
SOURCE = {"revision": REVISION, "sha256": "68c45b8331d1ded66b99c058801f53fedac1bfbdd7db636ab5516885d7ac6aa2"}
EXPORT = "3625a3011749385dc8eec8c886b4615e685e2fdd71e697e848396415616edef2"
NATIVE = "7dd5da015444b210ac1e8f7d8201bb92f8a9cd0b73be9dded52f03c84934f611"
HOST = "aa0b285069d3ce074ab7ed935f4a51eda477b150c1771a9309d4b4a16eee489e"


def selected(root):
    from scripts import preview_export
    from scripts.stage import HISTORICAL_MODULES as MODULES

    preview_export.verify(root, EXPORT)
    raw = read(root / "manifest.json")
    require(digest(raw) == EXPORT, "changed selection")
    manifest = json.loads(raw)
    require(manifest["source"] == SOURCE and manifest["native_manifest"] == NATIVE,
            "different source selection")
    names = MODULES | {"bin/ud2", "versions.env", "requirements.txt", "pipeline.py"}
    contents = {"engine/" + name: read(root / "host" / name) for name in names}
    contents[READER] = read(root / "host" / READER)
    require(digest(encode({k: digest(v) for k, v in contents.items()})) == HOST, "wrong selected host")
    return contents


def package_manifest(files):
    runtime = {k.removeprefix("engine/"): v for k, v in files.items()
               if k.startswith("engine/") and k != METADATA}
    require(len(runtime) == 18 and EXEC <= files.keys(), "unexpected runtime inventory")
    return encode(dict(build="rattle", qualified=False, scope="private-preview-7ce4ea05", sha256=runtime))


def transfer_bytes(files, info, readback_sha256):
    hashes = {"compiler", "bazel", "worker", "receipt", "actions", "dock"}
    fixed = dict(schema="preview-readback-v1", revision=REVISION, manifest=NATIVE,
                 qualified=False, programs=8, artifacts=28)
    require(isinstance(info, dict) and info.keys() == hashes | fixed.keys()
            and all(isinstance(info[k], str) and re.fullmatch("[0-9a-f]{64}", info[k]) for k in hashes)
            and all(type(info[k]) is type(v) and info[k] == v for k, v in fixed.items())
            and digest(report_bytes(info)) == readback_sha256, "different native readback")
    require(isinstance(files, dict) and {DOCK, METADATA} <= files.keys(), "missing engine files")
    host = {k: v for k, v in files.items() if k not in (DOCK, METADATA)}
    require(digest(encode(host)) == HOST and files[DOCK] == info["dock"]
            and files[METADATA] == digest(package_manifest(files)), "mixed host, executable or scope")
    return encode(dict(schema="private-export03-v1", source=SOURCE, export=EXPORT, readback=info,
                       readback_sha256=readback_sha256, files=files))


def verify(bundle, pin):
    require(not bundle.is_symlink(), "linked transfer")
    raw = read(bundle / "transfer.json")
    require(digest(raw) == pin, "wrong transfer digest")
    record = json.loads(raw)
    require(isinstance(record, dict) and {"files", "readback", "readback_sha256"} <= record.keys()
            and raw == transfer_bytes(record["files"], record["readback"], record["readback_sha256"]),
            "wrong transfer or selection")
    files = {**record["files"], "transfer.json": pin}
    check_tree(bundle, files, EXEC)
    for path in (bundle, *bundle.rglob("*")):
        name = str(path.relative_to(bundle))
        expected = 0o600 if name in files and name not in EXEC else 0o700
        require(stat.S_IMODE(path.lstat().st_mode) == expected, "wrong private permissions")
    return record


def prepare(selection, build, dest, *, compiler, bazel, receipt, worker, dock, readback, readback_sha256):
    from scripts import preview_readback

    for root in (selection, build):
        require(not dest.resolve().is_relative_to(root.resolve()), "use a separate transfer directory")
    contents = selected(selection)
    saved = read(readback)
    require(digest(saved) == readback_sha256, "wrong independent readback digest")
    # EXPORT02 has the same native manifest. Replay the entire build under
    # the fixed EXPORT03 revision, including the final exit and command.
    info = preview_readback.readback(build, revision=REVISION, manifest=NATIVE,
                                     compiler=compiler, bazel=bazel, receipt=receipt)
    require(saved == report_bytes(info) and info["worker"] == worker and info["dock"] == dock
            and info["compiler"] == compiler and info["bazel"] == bazel and info["receipt"] == receipt,
            "build differs from independent evidence")
    contents[DOCK] = read(build / "records/dock")
    require(digest(contents[DOCK]) == dock and read(build / "records/dock.verdict") == contents[DOCK],
            "different executable or verdict")
    files = {name: digest(data) for name, data in contents.items()}
    contents[METADATA] = package_manifest(files)
    files[METADATA] = digest(contents[METADATA])
    contents["transfer.json"] = transfer_bytes(files, info, readback_sha256)
    pin = digest(contents["transfer.json"])
    write_tree(dest, contents)
    for directory in {p for name in contents for p in Path(name).parents}:
        (dest / directory).chmod(0o700)
    verify(dest, pin)
    return pin


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True, dest="action")
    stage = actions.add_parser("prepare")
    for key in ("selection", "build", "dest"):
        stage.add_argument(key, type=Path)
    stage.add_argument("--readback", type=Path, required=True)
    for key in ("readback-sha256", "compiler", "bazel", "receipt", "worker", "dock"):
        stage.add_argument("--" + key, required=True)
    verify_cmd = actions.add_parser("verify")
    verify_cmd.add_argument("bundle", type=Path)
    verify_cmd.add_argument("--transfer", required=True)
    args = vars(parser.parse_args())
    if args.pop("action") == "prepare":
        print(prepare(**args))
    else:
        print(report_bytes(verify(args["bundle"], args["transfer"])["readback"]).decode(), end="")
