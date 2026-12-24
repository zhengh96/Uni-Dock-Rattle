"""Audit a closed EXPORT03 receiver archive without running any received program."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import sys
import tarfile

from rdkit import rdBase
import yaml

from scripts import preview_consume02_audit as prior, preview_consumer_next as export
from scripts.preview_consumer_4dd4 import check_tree, encode, read, require
from scripts.preview_consumer_rotor import digest, report_bytes


IMAGE = "sha256:6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969"
MATERIAL = {**prior.MATERIAL, "staged.sha256": "eab30bdb77d672ba54d31d4d9c3320cfa3464ef8c2d1b4e7afa2b16c4abcf483"}
PINS = ("attempt", "controller", "transfer", "readback", "receipt", "dock",
        "source", "config", "ligand", "receptor")


def host(root, token):
    """The old receiver sent 941 files. EXPORT03 adds one verifier."""
    expected = set(prior.OUTER) | {"attempt.sha256", "results", "exit", "missing.log", "docker-client"}
    client = root / "docker-client"
    require({p.name for p in root.iterdir()} == expected and client.is_dir()
            and not client.is_symlink() and not any(client.iterdir()), "unexpected receiver inventory")
    inventory = read(root / "attempt.sha256")
    require(digest(inventory) == token, "wrong attempt digest")
    # Ignore any filenames supplied by the inventory itself.
    files = {}
    for name in prior.OUTER:
        require((root / name).lstat().st_size <= 66 * 1024**2, "oversized archive")
        files[name] = read(root / name)
    require(inventory == "".join(f"{digest(v)}  {k}\n" for k,v in files.items()).encode(),
            "attempt inventory differs")
    require(files["status"] == read(root / "exit") == b"0\n" and files["pipeline.exit"] == b"0\n0\n"
            and files["stage.log"] == b"Sent 942 regular files\n"
            and not any((read(root / "missing.log"), files["container.log"], files["launch.log"])),
            "unsuccessful EXPORT03 receiver")
    return files


def launch(outer, bundle, readback, *, transfer, native, controller, receipt, dock):
    """Bind the nine invocation fields to external pins and the actual closed paths."""
    argv = outer["invocation"].decode().splitlines()
    require(len(argv) == 9 and re.fullmatch(r"0|[1-9][0-9]*", argv[5]), "invalid invocation")
    expected = [IMAGE, str(bundle), transfer, str(readback), native, argv[5], controller, receipt, dock]
    require(outer["invocation"] == ("\n".join(expected)+"\n").encode()
            and digest(outer["controller.sha256"]) == controller, "wrong receiver or inputs")
    return int(argv[5])


def environment(results, listing, cpu, inputs):
    require(results["exit"] == b"0\n" and not results["consumer.log"], "failed archived consumer")
    for name, pin in MATERIAL.items():
        require(digest(results[name]) == pin, "different receiver inventory")
    staged = set(results["staged.sha256"].splitlines())
    prior.controller_names(listing, 16)
    controller = set(listing.splitlines())
    require(len(staged) == 8 and staged <= controller
            and f"{MATERIAL['staged.sha256']}  staged.sha256".encode() in controller, "mixed controller")
    prior.check_transcript(results["transcript"], cpu, inputs)


def reconcile(outer, results, use, common, inputs, dependency_ns, receipt):
    hashes = {k:digest(v) for k,v in use.items() if k != "consumer.json"}
    body = encode(dict(common, inputs=inputs, hashes=hashes, schema="private-1g9v-consumer-v1"))
    require(use["consumer.json"] == body and results["consumer.pin"] == (digest(body)+"\n").encode(),
            "different receiver receipt")
    expected = dict(common, consumer=digest(body), dependency_install_ns=dependency_ns,
                    source=export.SOURCE, export=export.EXPORT, receipt=receipt)
    require(outer["readback.log"] == report_bytes(expected), "different EXPORT03 host report")


def verify(root, bundle, readback, data, *, attempt_sha256, controller_sha256, transfer_sha256,
           readback_sha256, receipt_sha256, dock_sha256, source_sha256, config_sha256,
           ligand_sha256, receptor_sha256):
    for path in (root, bundle, readback, data):
        require(path == path.resolve(strict=True), "expected absolute paths without links")
    require(bundle not in readback.parents and root not in readback.parents, "embedded readback")
    outer = host(root, attempt_sha256)
    cpu = launch(outer, bundle, readback, transfer=transfer_sha256, native=readback_sha256,
                 controller=controller_sha256, receipt=receipt_sha256, dock=dock_sha256)
    transfer = export.verify(bundle, transfer_sha256)
    build, files = transfer["readback"], transfer["files"]
    native = read(readback)
    require(digest(native) == readback_sha256 == transfer["readback_sha256"]
            and native == report_bytes(build) == outer["verified.json"]
            and receipt_sha256 == build["receipt"] and dock_sha256 == build["dock"] == files[export.DOCK],
            "different build credentials")

    results = prior.unpack(outer["results.tar"], prior.members(files))
    check_tree(root / "results", {k:digest(v) for k,v in results.items()}, set())
    require(results["verified.json"] == results["readback.json"] == native
            and results["transfer.json"] == read(bundle / "transfer.json"), "mixed transfer")
    pins = {"ligand.dms": ligand_sha256, "receptor.dms": receptor_sha256}
    environment(results, outer["controller.sha256"], cpu, pins)
    # The shared settings reader checks literal Outputs.dir == "out" before any Path conversion.
    ligand = prior.inputs(results, data, pins, source_sha256, config_sha256)
    use = {k.removeprefix("use/"):v for k,v in results.items() if k.startswith("use/")}
    start, installed, end = prior.clocks(results)
    info = prior.installation(use, files, cpu)
    costs, usage = prior.calls(use, config_sha256, pins, cpu, installed, end)
    require(info["elapsed_ns"] <= json.loads(use["first.json"])["started_ns"] - installed,
            "installation overlaps first search")
    seen = prior.observed(use, config_sha256, pins, ligand)
    common = dict(transfer=transfer_sha256, readback=readback_sha256, engine=dock_sha256,
                  manifest=files[export.METADATA], qualified=False, config=config_sha256,
                  install=info, costs=costs, dock_usage=usage, **seen)
    reconcile(outer, results, use, common, pins, installed-start, receipt_sha256)
    return dict(schema="export03-consumer-audit-v1", qualified=False, transfer_files=len(files)+1,
                installed_bytes=info["installed_bytes"], dependency_install_ns=installed-start,
                runtime_copy_ns=info["elapsed_ns"], searches=len(prior.SEARCHES), replies=len(usage),
                poses=seen["poses"], costs=costs, recorded_dock_usage=usage)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "bundle", "readback", "data"):
        parser.add_argument(name, type=Path)
    for name in PINS:
        parser.add_argument("--"+name+"-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        with rdBase.BlockLogs():
            summary = verify(**vars(args))
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, RuntimeError,
            sqlite3.Error, tarfile.TarError, yaml.YAMLError):
        print("EXPORT03 consumer audit rejected", file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
