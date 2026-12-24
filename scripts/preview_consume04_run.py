"""Replay a closed private EXPORT04 attempt without executing received code."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
import tarfile

from rdkit import rdBase
import yaml

from scripts import preview_consume02_audit as records, preview_consume03_audit as transport
from scripts import preview_consume04 as export
from scripts.preview_consumer_4dd4 import check_tree, encode, read, require
from scripts.preview_consumer_rotor import digest, report_bytes


MATERIAL = {**records.MATERIAL, "staged.sha256": "5c19decfef8428d3c774152b5c834e7b7ed225ca6ca1f93eccea9f4dd513ea49"}


def environment(results, listing, cpu, inputs):
    require(results["exit"] == b"0\n" and not results["consumer.log"], "failed archived consumer")
    for name, pin in MATERIAL.items():
        require(digest(results[name]) == pin, "wrong EXPORT04 receiver materials")
    records.controller_names(listing, 16)
    staged = results["staged.sha256"]
    records.controller_names(staged, 8)
    subset = set(staged.splitlines()) | {f"{digest(staged)}  staged.sha256".encode()}
    require(subset <= set(listing.splitlines()), "mixed controller")
    records.check_transcript(results["transcript"], cpu, inputs)


def verify(root, bundle, readback, data, *, cpu, attempt_sha256, controller_sha256, transfer_sha256,
           readback_sha256, receipt_sha256, dock_sha256, source_sha256, config_sha256,
           ligand_sha256, receptor_sha256):
    for path in (root, bundle, readback, data):
        require(path == path.resolve(strict=True), "expected absolute paths without links")
    require(bundle not in readback.parents and root not in readback.parents, "embedded readback")
    # EXPORT03's host envelope (942 files and nine launch fields) is unchanged.
    outer = transport.host(root, attempt_sha256)
    observed = transport.launch(outer, bundle, readback, transfer=transfer_sha256, native=readback_sha256,
                                controller=controller_sha256, receipt=receipt_sha256, dock=dock_sha256)
    require(type(cpu) is int and observed == cpu, "unexpected launch CPU")
    transfer = export.verify(bundle, transfer_sha256, readback=readback, readback_sha256=readback_sha256,
                             receipt=receipt_sha256, dock=dock_sha256)
    files = transfer["files"]
    native = report_bytes(transfer["readback"])
    require(outer["verified.json"] == native, "changed host readback")
    results = records.unpack(outer["results.tar"], records.members(files))
    check_tree(root / "results", {k: digest(v) for k, v in results.items()}, set())
    require(results["verified.json"] == results["readback.json"] == native
            and results["transfer.json"] == read(bundle / "transfer.json"), "mixed transfer")

    pins = {"ligand.dms": ligand_sha256, "receptor.dms": receptor_sha256}
    environment(results, outer["controller.sha256"], cpu, pins)
    ligand = records.inputs(results, data, pins, source_sha256, config_sha256)
    use = {k.removeprefix("use/"): v for k, v in results.items() if k.startswith("use/")}
    start, installed, end = records.clocks(results)
    info = records.installation(use, files, cpu)
    costs, usage = records.calls(use, config_sha256, pins, cpu, installed, end)
    require(info["elapsed_ns"] <= json.loads(use["first.json"])["started_ns"] - installed,
            "installation overlaps first search")
    seen = records.observed(use, config_sha256, pins, ligand)

    common = dict(transfer=transfer_sha256, readback=readback_sha256, engine=dock_sha256,
                  manifest=files[export.METADATA], qualified=False, config=config_sha256,
                  install=info, costs=costs, dock_usage=usage, **seen)
    hashes = {k: digest(v) for k, v in use.items() if k != "consumer.json"}
    body = encode(dict(common, inputs=pins, hashes=hashes, schema="private-1g9v-consumer-v1"))
    require(use["consumer.json"] == body and results["consumer.pin"] == (digest(body)+"\n").encode(),
            "different receiver receipt")
    expected = dict(common, consumer=digest(body), dependency_install_ns=installed-start,
                    source=export.SOURCE, export=export.EXPORT, receipt=receipt_sha256)
    require(outer["readback.log"] == report_bytes(expected), "different EXPORT04 host report")
    return dict(schema="export04-consumer-audit-v1", qualified=False, transfer_files=len(files)+1,
                revision=export.REVISION, dock=dock_sha256, attempt=attempt_sha256, cpu=cpu,
                installed_bytes=info["installed_bytes"], dependency_install_ns=installed-start,
                runtime_copy_ns=info["elapsed_ns"], searches=len(records.SEARCHES), replies=len(usage),
                poses=seen["poses"], costs=costs, recorded_dock_usage=usage)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "bundle", "readback", "data"):
        parser.add_argument(name, type=Path)
    for name in transport.PINS:
        parser.add_argument("--"+name+"-sha256", required=True)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        with rdBase.BlockLogs():
            summary = verify(**vars(args))
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, RuntimeError,
            sqlite3.Error, tarfile.TarError, yaml.YAMLError):
        print("EXPORT04 consumer audit rejected", file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
