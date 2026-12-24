"""Bind the classic saved CPU image to a reviewed package before executing it."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

from scripts import container_audit as audit, container_context as context
from scripts.container_audit import Incomplete, require


# Uncompressed DiffIDs of the linux/amd64 Python base in containers/runtime/Dockerfile.
BASE = [
    "ec942b7e34ffedd8bc90eaa194d0b91defc1448e9ba4e797e025c7fcb0bbc7c2",
    "8ca34f78e3ad2524d3ee99d3b3e2de845d8121471bed663e34e824d5034a6822",
    "7f994399561c73214bff221ee3589890af6e0759b9849c7d1851957f2d2e3bf3",
    "5aaee08f4c362a8feac4765509abfb2a794241a9116ae2ad893d8e87c8f113f6",
]
ENV_DIGEST = "3260a61a45c973ea3fecf50a240299918b3d8370677f94c267c0661b7542c14f"
SITE = PurePosixPath("usr/local/lib/python3.12/site-packages")


def _launch(cfg, args):
    labels = {"org.opencontainers.image.revision": args.source_commit,
              "org.unidock.context.sha256": args.context_sha256,
              "org.unidock.manifest.sha256": args.manifest_sha256,
              "org.opencontainers.image.title": "Uni-Dock-Rattle CPU"}
    env = json.dumps(cfg.get("Env"), separators=(",", ":")).encode()
    require(cfg.get("Entrypoint") == ["python3", "-IB", "/opt/udr/bin/ud2"]
            and cfg.get("Cmd") == ["--help"] and cfg.get("User") == "65532:65532"
            and cfg.get("WorkingDir") == "/work" and cfg.get("Volumes") is None
            and cfg.get("Healthcheck") is None and cfg.get("Labels") == labels
            and sha256(env).hexdigest() == ENV_DIGEST, "launch_config")


def _package(tar, args):
    names = context.HOST | context.PROGRAMS | {"manifest.json"}
    files = {"opt/udr/"+name: name for name in names}
    folders = {str(p) for name in files for p in PurePosixPath(name).parents if str(p) != "."}
    opaque = "opt/udr/.wh..wh..opq"
    require(set(tar.getnames()) == files.keys() | folders | {opaque}, "package_paths")
    for folder in folders:
        require(tar.getmember(folder).isdir(), "parent_type")
    _empty_marker(tar.getmember(opaque))
    hashes = {}
    for path, key in files.items():
        item = tar.getmember(path)
        mode = 0o755 if key in context.PROGRAMS else 0o644
        require(item.isfile() and item.mode == mode, "package_mode")
        with tar.extractfile(item) as stream:
            hashes[key] = audit._hash(stream)
    require(hashes.pop("manifest.json") == args.manifest_sha256
            and hashes["libexec/dock"] == args.dock_sha256, "package_pin")
    with tar.extractfile("opt/udr/manifest.json") as stream:
        require(audit._json(stream.read()) == dict(build="rattle", sha256=hashes), "file_hashes")


def _empty_marker(item):
    require(item.isfile() and item.size == 0, "opacity_marker")


def _check_layer(tar, index, args):
    # Restrict the recipe rather than interpret arbitrary overlay operations.
    for item in tar:
        require(item.uid == item.gid == 0 and not item.pax_headers
                and (item.isdir() and item.mode == 0o755
                     or item.isfile() and item.mode in (0o644, 0o755)), "member_type")
        if index == 0:
            path = PurePosixPath(item.name)
            require(SITE in path.parents or item.isdir() and (path == SITE or path in SITE.parents),
                    "site_path")
    if index == 1:
        _package(tar, args)
    elif index == 2:
        require(set(tar.getnames()) == {"work", "work/.wh..wh..opq"}
                and tar.getmember("work").isdir(), "final_layer")
        _empty_marker(tar.getmember("work/.wh..wh..opq"))


def _bind(args, report):
    require(report["status"] in ("blocked", "screen_passed"), "incomplete_audit")
    layers = report["layer_sha256"]
    require(layers[:-3] == BASE, "base_or_layer_count")
    with args.archive.open("rb") as stream, tarfile.open(fileobj=stream, mode="r:") as image:
        record, = audit._json(image.extractfile("manifest.json").read())
        _launch(audit._json(image.extractfile(record["Config"]).read())["config"], args)
        for index, path in enumerate(record["Layers"][-3:]):
            with image.extractfile(path) as raw, tarfile.open(fileobj=raw, mode="r:") as tar:
                _check_layer(tar, index, args)
        require(audit._hash(stream) == report["archive_sha256"], "archive_changed")


def main(argv=None):
    result = dict(package_matches=False, screen="incomplete")
    parser = audit._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--image-id", required=True)
    parser.add_argument("--source-commit", required=True)
    for name in ("context", "manifest", "dock"):
        parser.add_argument("--"+name+"-sha256", required=True)
    try:
        args = parser.parse_args(argv)
        require(re.fullmatch("[0-9a-f]{40}", args.source_commit)
                and all(re.fullmatch("[0-9a-f]{64}", s) for s in
                        (args.context_sha256, args.manifest_sha256, args.dock_sha256)), "pins")
        report = audit.audit(args.archive, args.image_id)
        result.update(screen=report["status"], archive_sha256=report.get("archive_sha256"))
        _bind(args, report)
        result.update(package_matches=True, image_id=args.image_id, source_commit=args.source_commit,
                      manifest_sha256=args.manifest_sha256, context_sha256=args.context_sha256,
                      dock_sha256=args.dock_sha256)
    except Incomplete as exc:
        result["reason"] = str(exc)
    except (OSError, EOFError, tarfile.TarError, ValueError, KeyError, TypeError, AttributeError,
            IndexError, OverflowError, RecursionError):
        result["reason"] = "unreadable"
    print(json.dumps(result, sort_keys=True))
    return 0 if result["package_matches"] and result["screen"] == "screen_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
