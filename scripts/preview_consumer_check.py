"""Recheck a private 4dd4e122 consumer result without executing its contents."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

import yaml

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.coverage_samples import _executable_segments, _JSON
from examples.tyk2 import run as demo
from scripts import preview_consumer_4dd4 as source, preview_user
from scripts.preview_consumer_4dd4 import read, require
from scripts.stage import HISTORICAL_MODULES as MODULES


RUNS = ("search/run-1", "search/run-2", "direct")
LABELS = ("demo", "cli", "reader")


def record(path, pin=None):
    raw = read(path)
    if pin is not None:
        require(sha256(raw).hexdigest() == pin, "wrong digest for " + path.name)
    return _JSON.decode(raw.decode("utf-8"))


def inventory(root, files, expected):
    names = {"installed/" + n for n in files} | {"search/summary.json"}
    names.update(f"{label}.{ext}" for label in LABELS for ext in ("json", "out", "err"))
    for run in RUNS:
        names.update(f"{run}/{name}" for name in ("input.yaml", "ud.log", source.SDF))
        if run != "direct":
            names.add(run + "/console.log")
    require(expected.keys() == names, "missing or extra consumer records")
    directories = {p for name in names for p in (root / name).parents if p.is_relative_to(root)}
    for path in root.rglob("*"):
        name = str(path.relative_to(root))
        require(not path.is_symlink() and (path in directories if path.is_dir()
                else name in names or name == "consumer.json"), "unexpected or linked result")
    actual = {name: sha256(read(root / name)).hexdigest() for name in names}
    require(expected == actual, "result inventory changed")
    require(all(actual["installed/" + n] == token for n, token in files.items()),
            "installed files differ from the transfer")
    return actual


def duration(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def commands(root, manifest):
    # Resolve no paths from command records. Only compare them as historical strings.
    calls = {label: record(root / (label + ".json")) for label in LABELS}
    demo_call = calls["demo"]
    require(len(demo_call["command"]) == 11, "unexpected example command")
    base = Path(demo_call["cwd"])
    python, data = map(Path, (demo_call["command"][0], demo_call["command"][7]))
    require(all(p.is_absolute() and ".." not in p.parts for p in (base, python, data)),
            "expected absolute launch paths")
    work = base / "installed"
    args = {
        "demo": [work / source.TOOLS[0], work / "engine", data, base / "search",
                 "--manifest-sha256", manifest],
        "cli": [work / "engine/bin/ud2", "input.yaml"],
        "reader": [work / source.TOOLS[1], data / source.LIGAND, base / RUNS[1] / "out",
                   base / "direct/out", "--ligand-sha256", source.INPUTS[source.LIGAND],
                   "--num-pose", "3"],
    }
    for label, call in calls.items():
        cwd = base / "direct" if label == "cli" else base
        cmd = [str(python), "-I", "-B", "-X", f"pycache_prefix={cwd / 'cache'}", *map(str, args[label])]
        require(call["cwd"] == str(cwd) and call["command"] == cmd
                and type(call["exit"]) is int and call["exit"] == 0
                and duration(call["seconds"]) and datetime.fromisoformat(call["started"]).tzinfo,
                f"changed or failed {label} command")
    return demo.config(data)


def verify(root, data, transfer, transfer_sha256, consumer_sha256):
    for path in (root, data, transfer):
        require(path.absolute() == path.resolve(strict=True), "linked source path")
    receipt = record(transfer, transfer_sha256)
    report = record(root / "consumer.json", consumer_sha256)
    files, info = receipt["files"], receipt["readback"]
    source.check_identity(info, files, receipt["export"])
    require(info["schema"] == "preview-readback-v1" and
            all(re.fullmatch("[0-9a-f]{64}", info[k])
                for k in ("worker", "compiler", "bazel", "actions", "receipt")), "invalid readback")
    host = MODULES | {"bin/ud2", "libexec/dock", "manifest.json", "pipeline.py",
                      "requirements.txt", "versions.env"}
    require(files.keys() == {"engine/" + name for name in host} | set(source.TOOLS),
            "unexpected package paths")
    actual = inventory(root, files, report["hashes"])
    _executable_segments(read(root / "installed/engine/libexec/dock"))
    manifest = files["engine/manifest.json"]
    require(report["transfer"] == transfer_sha256 and report["qualified"] is False
            and report["engine"] == info["dock"] and report["manifest"] == manifest
            and report["inputs"] == source.INPUTS == demo.INPUTS and report["packages"] == source.RUNTIME
            and report["python"].startswith("3.12.") and duration(report["install_seconds"])
            and report["installed_bytes"] == sum((root / "installed" / n).stat().st_size for n in files),
            "inconsistent consumer metadata")

    config = commands(root, manifest)
    expected = yaml.safe_dump(config, sort_keys=False).encode()
    status = f"CPU task screen\n{source.SDF}\n".encode()
    for run in RUNS:
        require(read(root / run / "input.yaml") == expected, "different search configuration")
        console = root / "cli.out" if run == "direct" else root / run / "console.log"
        require(read(root / run / "ud.log") == status and status in read(console),
                "different task or output in search log")
        require(actual[f"{run}/{source.SDF}"] == report["sdf"], "different search outputs")
    source.check_tree(data, source.INPUTS, set())
    ligand = demo.check_inputs(data.resolve())
    view = preview_user.check(data / source.LIGAND, root / RUNS[1] / "out", root / "direct/out",
                              ligand_sha256=source.INPUTS[source.LIGAND], num_pose=3)
    require(source.encode(view) == source.encode(record(root / "reader.out")), "different reader output")
    rows = demo.read_sdf(root / RUNS[0] / source.SDF, *ligand)
    summary = dict(engine=info["dock"], manifest=manifest, inputs=source.INPUTS, sdf=report["sdf"],
                   rdkit=demo.rdBase.rdkitVersion, poses=rows)
    require(source.encode(summary) == source.encode(record(root / "search/summary.json")),
            "different example summary")
    source.compare(summary, view, files, report["sdf"])
    require(type(report["poses"]) is int and report["poses"] == len(rows), "wrong recorded pose count")
    return dict(qualified=False, transfer=transfer_sha256, consumer=consumer_sha256,
                receipt=info["receipt"], engine=info["dock"], manifest=manifest,
                poses=len(rows), sdf=report["sdf"], searches=len(RUNS),
                hardware=config["Hardware"], advanced=config["Advanced"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("root", "data", "transfer"):
        parser.add_argument(path, type=Path)
    for pin in ("transfer", "consumer"):
        parser.add_argument("--" + pin + "-sha256", required=True)
    print(json.dumps(verify(**vars(parser.parse_args())), sort_keys=True))
