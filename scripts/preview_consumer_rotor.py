"""Prepare or check a private EXPORT02 runtime. Never execute its contents."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.preview_consumer_4dd4 import EXEC, check_tree, encode, read, require, write_tree


REVISION = "ae0835958e677b277804dc2cc1c791c43c7ca3ba"
EXPORT = "6af49c4b782b7e6c1e9882733fc331a3384da4e5dc80f71bab419fdcc12be5dc"
NATIVE = "7dd5da015444b210ac1e8f7d8201bb92f8a9cd0b73be9dded52f03c84934f611"
# Digest of the 17 selected runtime paths and the original standalone reader.
HOST = "f7dfe29836fee029063c65fdfc3e5c006be99158e7e60c073f8a45925c7f0822"
READER = "scripts/preview_user.py"
DOCK = "engine/libexec/dock"
METADATA = "engine/manifest.json"


def digest(raw):
    return sha256(raw).hexdigest()


def selected(root):
    from scripts import preview_export
    from scripts.stage import HISTORICAL_MODULES as MODULES

    preview_export.verify(root, EXPORT)
    manifest = json.loads(read(root / "manifest.json"))
    require(manifest["source"]["revision"] == REVISION and manifest["native_manifest"] == NATIVE,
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
    return encode(dict(build="rattle", qualified=False, scope="private-preview-ae083595", sha256=runtime))


def report_bytes(info):
    # Exact stdout format of the trusted preview_readback.py CLI.
    return (json.dumps(info, sort_keys=True, allow_nan=False) + "\n").encode()


def transfer_bytes(files, info, readback_sha256):
    hashes = {"compiler", "bazel", "worker", "receipt", "actions", "dock"}
    require(isinstance(info, dict)
            and info.keys() == hashes | {"revision", "manifest", "schema", "qualified", "programs", "artifacts"}
            and all(isinstance(info[k], str) and re.fullmatch("[0-9a-f]{64}", info[k]) for k in hashes)
            and info["schema"] == "preview-readback-v1" and info["revision"] == REVISION
            and info["manifest"] == NATIVE and info["qualified"] is False
            and info["programs"] == 8 and info["artifacts"] == 28
            and digest(report_bytes(info)) == readback_sha256,
            "different native readback")
    require(isinstance(files, dict) and {DOCK, METADATA} <= files.keys(), "missing engine files")
    host = {k: v for k, v in files.items() if k not in (DOCK, METADATA)}
    require(digest(encode(host)) == HOST and files[DOCK] == info["dock"]
            and files[METADATA] == digest(package_manifest(files)), "mixed host, executable or scope")
    return encode(dict(schema="private-export02-v1", export=EXPORT, readback=info,
                       readback_sha256=readback_sha256, files=files))


def verify(bundle, pin):
    require(not bundle.is_symlink(), "linked transfer")
    raw = read(bundle / "transfer.json")
    require(digest(raw) == pin, "wrong transfer digest")
    record = json.loads(raw)
    require(isinstance(record, dict)
            and record.keys() == {"schema", "export", "readback", "readback_sha256", "files"}
            and record["schema"] == "private-export02-v1" and record["export"] == EXPORT,
            "wrong transfer format or selection")
    require(raw == transfer_bytes(record["files"], record["readback"], record["readback_sha256"]),
            "wrong transfer or selection")
    check_tree(bundle, {**record["files"], "transfer.json": pin}, EXEC)
    return record


def prepare(selection, build, dest, *, compiler, bazel, receipt, worker, dock, readback, readback_sha256):
    from scripts import preview_readback

    for root in (selection, build):
        require(not dest.resolve().is_relative_to(root.resolve()), "use a separate transfer directory")
    contents = selected(selection)
    saved = read(readback)
    require(digest(saved) == readback_sha256, "wrong independent readback digest")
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
