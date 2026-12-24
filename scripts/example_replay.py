"""Replay or inspect a two-launch search with an independently approved runtime."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import time

from rdkit import Chem

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.corpus import unique
from bench.coverage_samples import _executable_segments
from bench.pose_count import POSE_LIMIT
from scripts import example_input, preview_user, stage
from scripts.preview_consumer_4dd4 import check_tree, encode, read, require


TIMEOUT = 300
LAUNCHER = "bin/ud2"
DOCK = "libexec/dock"
RUNTIME = stage.MODULES | set(stage.RIGHTS) | {LAUNCHER, DOCK, "pipeline.py", "requirements.txt", "versions.env"}
RUNS = ("one", "two")
OUTPUT = "out/ligand_1.sdf"
STATUS = b"CPU task screen\nout/ligand_1.sdf\n"


def package_check(package, pins):
    raw = read(package/"manifest.json")
    require(sha256(raw).hexdigest() == pins["manifest.json"], "wrong external manifest digest")
    meta = json.loads(raw, object_pairs_hook=unique)
    files = meta["sha256"]
    require(meta["build"] == "rattle" and set(files) == RUNTIME, "wrong runtime or inventory")
    require(all(files[name] == pins[name] for name in (LAUNCHER, DOCK)), "wrong external program digest")
    check_tree(package, {**files, "manifest.json": pins["manifest.json"]}, {LAUNCHER, DOCK})
    _executable_segments(read(package/DOCK))


def source_identity(ligand, dms):
    # Compare the original SDF with the DMS without calling the preparation adapter.
    raw = ligand.read_bytes()
    with Chem.ForwardSDMolSupplier(io.BytesIO(raw), removeHs=False) as reader:
        mol, = reader
    title = raw.splitlines()[0].decode("utf-8")
    require(mol is not None and mol.GetProp("_Name") == title, "ambiguous ligand")
    Chem.Kekulize(mol)
    atoms = [(a.GetAtomicNum(), a.GetFormalCharge()) for a in mol.GetAtoms()]
    bonds = {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx()))): b.GetBondTypeAsDouble()
             for b in mol.GetBonds()}
    require((title, atoms, bonds) == preview_user.graph(read(dms))[:3], "SDF and DMS identities differ")


def usage():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return children.ru_utime + children.ru_stime


def launch(package, work, calls):
    cmd = [sys.executable, "-IB", str(package/LAUNCHER), "input.yaml"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    call = dict(folder=work.name, command=cmd, timeout=False, timeout_s=TIMEOUT,
                started_utc=datetime.now(timezone.utc).isoformat(), returncode=None)
    calls.append(call)
    start, cpu = time.monotonic_ns(), usage()
    try:
        with (work/"stdout").open("xb") as out, (work/"stderr").open("xb") as err:
            with subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=out,
                                  stderr=err, start_new_session=True) as proc:
                try:
                    proc.wait(timeout=TIMEOUT)
                except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
                    call["timeout"] = isinstance(exc, subprocess.TimeoutExpired)
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    raise
                finally:
                    call["returncode"] = proc.returncode
    finally:
        call.update(wall_ns=time.monotonic_ns()-start, cpu_s=usage()-cpu)
    require(call["returncode"] == 0, "search failed")


def check_run(work, inputs):
    require(read(work/"stdout") == read(work/"ud.log") == STATUS and not read(work/"stderr"),
            "unexpected launcher logs")
    outputs = {name: sha256(read(work/name)).hexdigest() for name in (OUTPUT, "stdout", "stderr", "ud.log")}
    files = {**inputs, **outputs}
    check_tree(work, files, set())
    return files


def inspect(dest, manifest, pin):
    case = dest/"case"
    expected = {**manifest["files"], "manifest.json": pin}
    check_tree(case, expected, set())
    files = {"case/"+k: v for k, v in expected.items()}
    inputs = {k: v for k, v in manifest["files"].items() if k != "request.txt"}
    for name in RUNS:
        files.update({name+"/"+k: v for k, v in check_run(dest/name, inputs).items()})
    output = preview_user.check(case/"data/ligand.dms", *(dest/n/"out" for n in RUNS),
                                ligand_sha256=inputs["data/ligand.dms"], num_pose=POSE_LIMIT)
    return dict(inputs=manifest, output=output, files=files,
                archive_bytes=sum((dest/name).stat().st_size for name in files))


def check_center(report):
    # The regenerated input binds the coordinates to the command. Compare
    # decimal spellings exactly so a nonzero string cannot underflow to zero.
    center = report.get("center")
    require(isinstance(center, list) and len(center) == 3, "invalid receipt center")
    for text, value in zip(center, report["inputs"]["center"], strict=True):
        require(isinstance(text, str) and re.fullmatch(
            r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", text),
            "invalid receipt center coordinate")
        try:
            require(Decimal(text) == Decimal(str(value)), "receipt center differs from prepared input")
        except InvalidOperation as exc:
            raise ValueError("invalid receipt center exponent") from exc


def check_calls(report):
    calls = report["calls"]
    for name, call in zip(RUNS, calls, strict=True):
        command = call["command"]
        require(call["folder"] == name and type(call["returncode"]) is int
                and call["returncode"] == 0 and call["timeout"] is False and call["timeout_s"] == TIMEOUT
                and command == calls[0]["command"] and len(command) == 4 and command[1] == "-IB"
                and command[2].endswith("/"+LAUNCHER) and command[3] == "input.yaml",
                "inconsistent launch record")
        require(call["sdf_sha256"] == report["files"][name+"/"+OUTPUT], "output changed after launch")
    for cost in [report, *calls]:
        require(type(cost["wall_ns"]) is int and cost["wall_ns"] > 0
                and type(cost["cpu_s"]) in (int, float) and 0 <= cost["cpu_s"] < math.inf,
                "invalid launch costs")
    require(sum(call["wall_ns"] for call in calls) <= report["wall_ns"], "invalid total elapsed time")


def write(path, record):
    raw = encode(record)
    with path.open("xb") as f:
        f.write(raw)
    return sha256(raw).hexdigest()


def replay(package, ligand, receptor, dest, *, center, manifest_sha256, launcher_sha256,
           dock_sha256, receipt_sha256=None):
    pins = {"manifest.json": manifest_sha256, LAUNCHER: launcher_sha256, DOCK: dock_sha256}
    require(package.absolute() == package.resolve() and dest.absolute() == dest.resolve(),
            "use paths without links or parent traversal")
    package, dest = package.absolute(), dest.absolute()
    require(not dest.is_relative_to(package) and not package.is_relative_to(dest)
            and not dest.is_relative_to(stage.ROOT) and not package.is_relative_to(stage.ROOT),
            "use separate package and attempt directories outside the checkout")
    receipt = dest/"receipt.json"
    case = dest/"case"
    if receipt_sha256 is not None:
        raw = read(receipt)
        require(sha256(raw).hexdigest() == receipt_sha256, "wrong receipt digest")
        report = json.loads(raw, object_pairs_hook=unique)
        require(report["pins"] == pins and report["schema"] == "example-replay-v1"
                and report["qualified"] is False, "wrong receipt scope")
        check_tree(dest, {**report["files"], "receipt.json": receipt_sha256}, set())
        package_check(package, pins)
        manifest = example_input.check(ligand, receptor, case, center, report["case"])
        source_identity(ligand, case/"data/ligand.dms")
        require(raw == encode({**report, **inspect(dest, manifest, report["case"])}), "changed report")
        check_center(report)
        check_calls(report)
        return receipt_sha256

    dest.mkdir(mode=0o700)
    start, cpu = time.monotonic_ns(), time.process_time()+usage()
    report = dict(schema="example-replay-v1", qualified=False, pins=pins, calls=[],
                  started_utc=datetime.now(timezone.utc).isoformat(),
                  python=sys.version, platform=platform.platform(), center=[str(x) for x in center])
    step = "package"
    try:
        package_check(package, pins)
        step = "prepare"
        draft = dest/"preparing"
        pin = example_input.prepare(ligand, receptor, draft, center)
        report["case"] = pin
        draft.rename(case)
        manifest = example_input.check(ligand, receptor, case, center, pin)
        source_identity(ligand, case/"data/ligand.dms")
        inputs = {k: v for k, v in manifest["files"].items() if k != "request.txt"}
        for name in RUNS:
            step = name
            work = dest/name
            work.mkdir()
            (work/"data").mkdir()
            for rel in inputs:
                shutil.copyfile(case/rel, work/rel)
            check_tree(work, inputs, set())
            launch(package, work, report["calls"])
            package_check(package, pins)
            report["calls"][-1]["sdf_sha256"] = check_run(work, inputs)[OUTPUT]
            preview_user.poses(read(work/OUTPUT), preview_user.graph(read(case/"data/ligand.dms")), POSE_LIMIT)
        step = "compare"
        example_input.check(ligand, receptor, case, center, pin)
        report.update(inspect(dest, manifest, pin))
        check_tree(dest, report["files"], set())
        report.update(wall_ns=time.monotonic_ns()-start, cpu_s=time.process_time()+usage()-cpu)
        check_center(report)
        check_calls(report)
        return write(receipt, report)
    except (Exception, KeyboardInterrupt) as exc:
        report.update(stage=step, error=type(exc).__name__, detail=str(exc),
                      wall_ns=time.monotonic_ns()-start, cpu_s=time.process_time()+usage()-cpu)
        write(dest/"failure.json", report)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for mode in ("run", "verify"):
        cmd = commands.add_parser(mode)
        for name in ("package", "ligand", "receptor", "dest"):
            cmd.add_argument(name, type=Path)
        cmd.add_argument("--center", required=True, nargs=3, type=float)
        for name in ("manifest", "launcher", "dock"):
            cmd.add_argument("--"+name+"-sha256", required=True)
        if mode == "verify":
            cmd.add_argument("--receipt-sha256", required=True)
    print(replay(**vars(parser.parse_args())))


if __name__ == "__main__":
    main()
