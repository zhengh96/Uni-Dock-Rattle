"""Independently read one completed EXPORT02 attempt. Execute no received code."""
import argparse
import io
import json
from pathlib import Path
import re
import sqlite3
import sys
import tarfile

from rdkit import Chem, rdBase
import yaml

from bench.coverage_samples import _executable_segments, _JSON
from scripts import preview_consumer_rotor as export, preview_real_reader as reader, preview_user
from scripts.preview_consumer_4dd4 import EXEC, RUNTIME, check_tree, encode, read, require
from scripts.preview_consumer_rotor import digest


REQUEST = "31242398d6d6d95c8849455b97bb16b09eee143a2769a58dc6a58c8ce5d50275"
SEARCHES = ("first", "recorded-1", "recorded-2")
LOG = b"CPU task screen\nout/ligand_1.sdf\n"
SDF = "out/ligand_1.sdf"
OUTER = ("status", "finished", "started", "invocation", "controller.sha256", "launch.log",
         "verified.json", "stage.log", "container.log", "pipeline.exit", "results.tar", "readback.log")
MATERIAL = {
    "runtime.sha256": "28901455620c351e8573533f42c5885a81aa77ce1541d120559c7b7e014ffef9",
    "wheel.sha256": "2ec241690b83654e95fdedc82823566007f3f9e3a9aad472d83b7914ecc74ca9",
    "wheels.txt": "5d9151793ce8cbff520413fbe81c20bd9c07d90e9680accab24964c0fa33ece5",
    "staged.sha256": "c3d1f317de3db1095f30367a100c5b8c8a25c66b443bb744b6a84b0772947f99",
}


def success(files):
    require(files["status"] == files["exit"] == b"0\n" and files["pipeline.exit"] == b"0\n0\n"
            and files["stage.log"] == b"Sent 941 regular files\n"
            and files["missing.log"] == files["container.log"] == b"", "incomplete host attempt")


def attempt(root, token):
    inventory = read(root / "attempt.sha256")
    require(digest(inventory) == token, "untrusted attempt inventory")
    # Resolve only fixed names, never a filename taken from the manifest.
    lines = inventory.splitlines(keepends=True)
    require(len(lines) == len(OUTER), "incomplete attempt inventory")
    files = {}
    for name, line in zip(OUTER, lines, strict=True):
        path = root / name
        require(path.stat().st_size <= 66 * 1024**2, "oversized file")
        raw = read(path)
        require(line == f"{digest(raw)}  {name}\n".encode(), "attempt inventory mismatch")
        files[name] = raw
    for name in ("exit", "missing.log"):
        files[name] = read(root / name)
    success(files)
    return files


def members(files):
    names = set(MATERIAL) | {"exit", "finished", "consumer.log", "consumer.pin", "transcript",
                             "install-start", "installed", "search-end", "transfer.json",
                             "verified.json", "readback.json", "source.yaml", "input.yaml"}
    names.update("use/installed/" + name for name in files)
    names.update(("use/install.json", "use/consumer.json"))
    for label in (*SEARCHES, "reader"):
        names.update(f"use/{label}.{ext}" for ext in ("err", "out", "json"))
        if label in SEARCHES:
            names.update(f"use/{label}/{key}" for key in ("input.yaml", "ud.log", SDF))
        if label in SEARCHES[1:]:
            names.update(f"use/{label}/{key}" for key in ("usage.log", "request", "response"))
    return names


def unpack(raw, names):
    """Read the authenticated tar into memory, retaining no filesystem metadata."""
    pending = {"results/" + k for k in names}
    dirs = {str(p) for k in pending for p in Path(k).parents if p != Path(".")}
    contents = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for item in archive:
            name = item.name
            folder = name in dirs
            require((item.uid, item.gid) == (1001, 1001), "unexpected archive owner")
            executable = name.removeprefix("results/use/installed/") in EXEC
            require(item.mode == (0o700 if folder or executable else 0o600), "wrong return mode")
            if folder:
                require(item.isdir() and item.size == 0, "invalid directory")
                dirs.remove(name)
            else:
                require(name in pending and item.type == tarfile.REGTYPE and not item.issparse()
                        and 0 <= item.size <= len(raw), "unexpected or duplicate result")
                pending.remove(name)
                with archive.extractfile(item) as data:
                    contents[name.removeprefix("results/")] = data.read()
        tail = raw[archive.offset:]
        require(not dirs and not pending and len(tail) >= 1024 and not any(tail),
                "incomplete archive or trailing data")
    return contents


def commands(config, pins):
    # Historical in-container strings are compared literally and never executed.
    python, engine = "/work/clean/bin/python", "/work/results/use/installed/engine"
    wrapper = ("import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); "
               "from ud2.cli import main; raise SystemExit(main(['input.yaml'], binary=Path(sys.argv[2])))")
    instrumented = [python, "-IB", "-c", wrapper, engine, "/work/tools/profile_process"]
    return {"first": [engine + "/bin/ud2", "input.yaml"],
            "recorded-1": instrumented, "recorded-2": instrumented,
            "reader": [python, "-IB", "/work/tools/preview_real_reader.py", *SEARCHES[1:],
                       "--config-sha256", config, "--ligand-sha256", pins["ligand.dms"],
                       "--receptor-sha256", pins["receptor.dms"]]}


def calls(use, config, pins, cpu, start, end):
    costs, usage = {}, {}
    for name, argv in commands(config, pins).items():
        raw = use[name+".json"]
        child = _JSON.decode(raw.decode())
        limit = 120 if name == "reader" else 1950
        where = "/work/results/use" + ("/"+name if name in SEARCHES else "")
        recorded = name in SEARCHES[1:]
        keys = ("started_ns", "finished_ns", "elapsed_ns", "user_us", "system_us")
        times = {k: child[k] for k in keys}
        require(all(type(t) is int and t >= 0 for t in times.values()), "malformed time")
        require(raw == encode(dict(argv=argv, cwd=where, instrument=recorded, timed_out=False,
                                   exit=0, timeout_s=limit, affinity=[cpu], **times))
                and use[name+".err"] == b"", "different or unsuccessful child")
        elapsed = child["elapsed_ns"]
        require(start <= child["started_ns"] < child["finished_ns"] <= end
                and 0 < elapsed <= child["finished_ns"] - child["started_ns"] <= limit * 10**9,
                "incorrect command chronology")
        # This archived invocation had one logical CPU. Allow a microsecond
        # for rounding the two rusage fields independently.
        require(0 < (child["user_us"] + child["system_us"])*1000 <= elapsed + 1000,
                "impossible single-CPU cost")
        start = child["finished_ns"]
        costs[name] = {k: child[k] for k in ("elapsed_ns", "user_us", "system_us")}
        if recorded:
            m = re.fullmatch(rb"dock-rusage-us ([0-9]+) ([0-9]+)\n", use[name+"/usage.log"])
            require(m and 0 < int(m[1]) <= child["user_us"] and int(m[2]) <= child["system_us"],
                    "missing or inconsistent recorder cost")
            usage[name] = dict(user_us=int(m[1]), system_us=int(m[2]))
    return costs, usage


def heavy_columns(response, sdf):
    """After check_response, compare the five displayed per-site columns as well."""
    stream = io.BytesIO(response)
    stream.readline()
    with Chem.ForwardSDMolSupplier(io.BytesIO(sdf), sanitize=False, removeHs=False) as poses:
        for mol in poses:
            scores = stream.readline().split()
            if mol.HasProp("ud2_ring_bias_raw"):
                require(mol.GetProp("ud2_ring_bias_raw") == f"{float(scores[19]):.3f}", "wrong ring value")
            for _ in mol.GetAtoms():
                stream.readline()
            sites = [stream.readline().split() for _ in range(mol.GetNumHeavyAtoms())]
            for i, column in enumerate(("type", "class", "apolar", "polar", "hbond")):
                require(mol.GetProp("ud2_heavy_"+column) == " ".join(f"{float(v[i]):.4f}" for v in sites),
                        "wrong heavy site column")
            if stream.readline().split() != [b"none"]:
                require(stream.readline().split() == [b"terms"], "wrong FF footer")
    require(not stream.read().strip(), "unexpected trailing data")


def observed(use, config, pins, ligand):
    for name in SEARCHES:
        require(use[name+".out"] == use[name+"/ud.log"] == LOG, "unexpected screen status")
        require(digest(use[name+"/input.yaml"]) == config, "different configuration")
    cfg = reader.settings(use["first/input.yaml"], config)
    require(not cfg["Settings"].get("decomp") and digest(ligand) == pins["ligand.dms"],
            "unsupported decomposition or ligand")
    sdf = use["first/"+SDF]
    graph = preview_user.graph(ligand)
    limit = cfg["Advanced"]["num_pose"]
    rows = preview_user.poses(sdf, graph, limit)
    count = len(rows)
    reference = use["recorded-1/response"]
    for name in SEARCHES[1:]:
        request, response = use[name+"/request"], use[name+"/response"]
        require(use[name+"/"+SDF] == sdf and digest(request) == REQUEST
                and request == use["recorded-1/request"] and response == reference, "different screen results")
        reader.check_header(request, cfg, len(graph[1]))
        reader.check_response(response, sdf, count, False)
        heavy_columns(response, sdf)
    rebuilt = dict(config_sha256=config, ligand_sha256=pins["ligand.dms"],
                   receptor_sha256=pins["receptor.dms"], seed=cfg["Advanced"]["seed"],
                   request_sha256=REQUEST, response_sha256=digest(reference), sdf_sha256=digest(sdf),
                   num_pose=limit, count=count, rdkit=rdBase.rdkitVersion, poses=rows,
                   schema="preview-real-reader-v1")
    require(use["reader.out"] == export.report_bytes(rebuilt), "different reader output")
    return dict(poses=count, request=REQUEST, response=digest(reference), sdf=digest(sdf))


def clocks(results):
    stamps = [results[k] for k in ("install-start", "installed", "search-end")]
    require(all(re.fullmatch(rb"[0-9]+\.[0-9]{9}\n", s) for s in stamps), "incomplete clock")
    start, installed, end = (int(s.replace(b".", b"")) for s in stamps)
    require(start < installed < end, "out-of-order stages")
    return start, installed, end


def reconcile(use, common, pins, recorded_pin, summary, dependency_ns):
    hashes = {k: digest(v) for k, v in use.items() if k != "consumer.json"}
    expected = encode(dict(common, inputs=pins, hashes=hashes, schema="private-1g9v-consumer-v1"))
    token = digest(expected)
    require(expected == use["consumer.json"] and recorded_pin == (token+"\n").encode(),
            "consumer receipt differs from observations")
    require(summary == export.report_bytes(dict(common, consumer=token, dependency_install_ns=dependency_ns)),
            "host summary differs from observations")


def check_transcript(log, cpu, pins):
    """Each recorded field has a single reading, including conflicting values."""
    lines = log.splitlines()

    def single(field, expected, flags=0):
        rows = [line for line in lines if re.match(field, line.lstrip(), flags)]
        require(len(rows) == 1 and re.fullmatch(expected, rows[0], flags),
                "missing or inconsistent runtime record")

    single(rb"uid=", rb"uid=1001[ \t]+gid=1001(?:[ \t]+groups=1001)?")
    single(rb"NoNewPrivs:", rb"NoNewPrivs:[ \t]+1")
    single(rb"CapEff:", rb"CapEff:[ \t]+0{16}")
    single(rb"Cpus_allowed_list:", rb"Cpus_allowed_list:[ \t]+"+str(cpu).encode())
    single(rb"Python[ \t]", rb"Python 3\.12\.2")
    single(rb"use/consumer\.json:", rb"use/consumer\.json: OK")
    require(lines.count(b"No broken requirements found.") == 1, "missing runtime check")
    for name, version in RUNTIME.items():
        key = re.escape(name.encode()) + rb"[ \t]+"
        single(key, key + re.escape(version.encode()), re.I)
    for name, token in pins.items():
        suffix = b"  data/"+name.encode()
        require([line for line in lines if line.endswith(suffix)] == [token.encode()+suffix],
                "different runtime input")


def controller_names(listing, count):
    rows = listing.splitlines()
    require(len(rows) == count and all(re.fullmatch(rb"[0-9a-f]{64}  .+", row) for row in rows),
            "bad controller list")
    names = [row[66:] for row in rows]
    require(len(set(names)) == count, "duplicate controller file")
    return names


def environment(outer, results, transfer, readback, pins):
    image, bundle_path, token, readback_path, saved, core, control = outer["invocation"].decode().splitlines()
    # The historical paths may have been relocated. Never dereference them.
    bundle, report = Path(bundle_path), Path(readback_path)
    require(image == "sha256:6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969"
            and all(p.is_absolute() and ".." not in p.parts for p in (bundle, report))
            and bundle != report and bundle not in report.parents and report not in bundle.parents
            and token == transfer and saved == readback and re.fullmatch("0|[1-9][0-9]*", core)
            and digest(outer["controller.sha256"]) == control, "different launch")
    require(results["exit"] == b"0\n" and not results["consumer.log"], "unsuccessful install")
    for key, token in MATERIAL.items():
        require(digest(results[key]) == token, "different material inventory")
    # Check inventories and the retained transcript, not the vanished container filesystem.
    controller = outer["controller.sha256"].splitlines()
    names = controller_names(outer["controller.sha256"], 14)
    require(f"{MATERIAL['staged.sha256']}  staged.sha256".encode() in controller
            and set(results["staged.sha256"].splitlines()) <= set(controller), "different staged tools")
    require(outer["launch.log"] == b"SHA256SUMS: OK\n" + b"".join(name+b": OK\n" for name in names),
            "different controller checks")
    check_transcript(results["transcript"], int(core), pins)
    return int(core)


def inputs(results, data, pins, source_sha256, config_sha256):
    require(digest(results["source.yaml"]) == source_sha256, "different source settings")
    old = yaml.safe_load(results["source.yaml"])
    # Inspect the source path as text. Only the externally supplied data directory is opened.
    directory = Path(old["Inputs"]["ligand_dms_full"]).parent
    require(directory.is_absolute() and ".." not in directory.parts
            and old["Inputs"] == {k+"_dms_full": str(directory / (k+".dms")) for k in ("ligand", "receptor")},
            "different source materials")
    prefix = (str(directory) + "/").encode()
    require(results["source.yaml"].count(prefix) == 2
            and results["source.yaml"].replace(prefix, b"/work/data/") == results["input.yaml"],
            "unexpected changes outside input paths")
    cfg = reader.settings(results["input.yaml"], config_sha256)
    require(cfg["Settings"]["search_mode"] == "fast" and cfg["Advanced"]["seed"] == 1234567
            and cfg["Advanced"]["num_pose"] == 10, "unexpected settings migration")
    ligand = read(data / "ligand.dms")
    require(digest(ligand) == pins["ligand.dms"] and digest(read(data / "receptor.dms")) == pins["receptor.dms"],
            "different DMS")
    return ligand


def installation(use, files, cpu):
    size = 0
    for name, token in files.items():
        raw = use["installed/"+name]
        require(digest(raw) == token, "different installed bytes")
        size += len(raw)
    _executable_segments(use["installed/"+export.DOCK])
    elapsed = _JSON.decode(use["install.json"].decode())["elapsed_ns"]
    info = dict(installed_bytes=size, packages=RUNTIME, python="3.12.2", cpu=cpu, elapsed_ns=elapsed)
    require(type(elapsed) is int and elapsed > 0 and use["install.json"] == encode(info),
            "different installation")
    return info


def verify(root, bundle, readback, data, *, attempt_sha256, transfer_sha256, readback_sha256,
           source_sha256, config_sha256, ligand_sha256, receptor_sha256):
    for p in (root, bundle, readback, data):
        require(p.absolute() == p.resolve(strict=True), "unexpected link")
    parents = readback.absolute().parents
    require(bundle.absolute() not in parents and root.absolute() not in parents, "embedded readback")
    expected = set(OUTER) | {"results", "attempt.sha256", "missing.log", "exit", "docker-client"}
    client = root / "docker-client"
    require({p.name for p in root.iterdir()} == expected and not client.is_symlink()
            and client.is_dir() and not any(client.iterdir()), "unexpected host output")
    outer = attempt(root, attempt_sha256)
    transfer = export.verify(bundle, transfer_sha256)
    native = read(readback)
    require(digest(native) == readback_sha256 == transfer["readback_sha256"]
            and native == export.report_bytes(transfer["readback"]) == outer["verified.json"],
            "wrong independent readback")
    files = transfer["files"]
    results = unpack(outer["results.tar"], members(files))
    check_tree(root / "results", {k: digest(v) for k, v in results.items()}, set())
    require(results["verified.json"] == results["readback.json"] == native
            and results["transfer.json"] == read(bundle / "transfer.json"), "wrong received package")
    pins = {"ligand.dms": ligand_sha256, "receptor.dms": receptor_sha256}
    cpu = environment(outer, results, transfer_sha256, readback_sha256, pins)
    ligand = inputs(results, data, pins, source_sha256, config_sha256)
    start, installed, end = clocks(results)
    use = {k.removeprefix("use/"): v for k, v in results.items() if k.startswith("use/")}
    info = installation(use, files, cpu)
    costs, usage = calls(use, config_sha256, pins, cpu, installed, end)
    require(info["elapsed_ns"] <= _JSON.decode(use["first.json"].decode())["started_ns"] - installed,
            "installation exceeds pre-search interval")
    seen = observed(use, config_sha256, pins, ligand)
    common = dict(transfer=transfer_sha256, readback=readback_sha256, engine=files[export.DOCK],
                  manifest=files[export.METADATA], qualified=False, config=config_sha256,
                  install=info, costs=costs, dock_usage=usage, **seen)
    reconcile(use, common, pins, results["consumer.pin"], outer["readback.log"], installed-start)
    return dict(schema="export02-consumer-audit-v1", qualified=False, transfer_files=len(files)+1,
                installed_bytes=info["installed_bytes"], dependency_install_ns=installed-start,
                runtime_copy_ns=info["elapsed_ns"], searches=len(SEARCHES), replies=len(usage),
                poses=seen["poses"], costs=costs, recorded_dock_usage=usage)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "bundle", "readback", "data"):
        parser.add_argument(name, type=Path)
    for name in ("attempt", "transfer", "readback", "source", "config", "ligand", "receptor"):
        parser.add_argument("--"+name+"-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        with rdBase.BlockLogs():
            result = verify(**vars(args))
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, RuntimeError,
            sqlite3.Error, tarfile.TarError, yaml.YAMLError):
        print("EXPORT02 consumer audit rejected", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
