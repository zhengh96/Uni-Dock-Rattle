"""Run or verify two standard 1G9V launches, or explicitly record numerical streams."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import community_astex as case, example_replay as runtime, preview_real_reader as reader, preview_user
from scripts.preview_consume02_audit import REQUEST as HISTORICAL_REQUEST
from scripts.preview_consumer_4dd4 import check_tree, encode, read, require


RECORDER = "83f19e7a9fa893f2170919509c25b8a7dfe4a31b398bf2d4c6198b577d6d97c7"
WRAPPER = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
           "from ud2.cli import main; raise SystemExit(main(['input.yaml'], binary=Path(sys.argv[2])))")
TIMEOUT = 1950


def digest(raw):
    return sha256(raw).hexdigest()


def command(package, dest, record_streams):
    if not record_streams:
        return [sys.executable, "-IB", str(package/runtime.LAUNCHER), "input.yaml"]
    return [sys.executable, "-IB", "-c", WRAPPER, str(package), str(dest/"profile_process")]


def launch(package, work, calls, record_streams):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PANEL_", "PYTHON"))}
    if record_streams:
        env.update(PANEL_BINARY=str(package/runtime.DOCK), PANEL_MODE="plain")
    env.update(PATH=str(Path(sys.executable).parent) + os.pathsep + os.defpath,
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               RAYON_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    call = dict(folder=work.name, command=command(package, work.parent, record_streams), timeout_s=TIMEOUT,
                started_ns=time.time_ns(), returncode=None, timeout=False)
    calls.append(call)
    wall, cpu = time.monotonic_ns(), runtime.usage()
    try:
        with (work/"stdout").open("xb") as out, (work/"stderr").open("xb") as err:
            with subprocess.Popen(call["command"], cwd=work, env=env, stdin=subprocess.DEVNULL,
                                  stdout=out, stderr=err, start_new_session=True) as proc:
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
        call.update(wall_ns=time.monotonic_ns()-wall, cpu_s=runtime.usage()-cpu)
    require(call["returncode"] == 0, "search process failed")


def run_files(work, config, record_streams):
    current = {"data/"+key: pin for key, pin in case.INPUTS.items()}
    current["input.yaml"] = config
    if record_streams:
        for rel in ("usage.log", "request", "response"):
            current[rel] = digest(read(work/rel))
    return runtime.check_run(work, current)


def inspect(dest, package, calls, config, record_streams):
    files = {"profile_process": RECORDER} if record_streams else {}
    usage = {}
    for name, call in zip(runtime.RUNS, calls, strict=True):
        require(call["folder"] == name and call["command"] == command(package, dest, record_streams)
                and call["timeout"] is False and call["timeout_s"] == TIMEOUT
                and type(call["returncode"]) is int and call["returncode"] == 0
                and type(call["started_ns"]) is int and call["started_ns"] > 0
                and type(call["wall_ns"]) is int and call["wall_ns"] > 0
                and type(call["cpu_s"]) in (int, float) and 0 <= call["cpu_s"] < math.inf,
                "invalid process record")
        work = dest/name
        current = run_files(work, config, record_streams)
        require(current == call.get("files"), "files changed since launch")
        checkpoint = name+".json"
        require(read(dest/checkpoint) == encode(call), "launch record changed")
        files[checkpoint] = digest(encode(call))
        if record_streams:
            tail = read(work/"usage.log").splitlines()
            match = tail and re.fullmatch(rb"dock-rusage-us (\d+) (\d+)", tail[-1])
            require(match, "missing numerical process costs")
            usage[name] = dict(user_us=int(match[1]), system_us=int(match[2]))
        files.update({name+"/"+rel: token for rel, token in current.items()})
    if not record_streams:
        output = preview_user.check(dest/runtime.RUNS[0]/"data/ligand.dms",
                                    *(dest/n/"out" for n in runtime.RUNS),
                                    ligand_sha256=case.INPUTS["ligand.dms"], num_pose=10)
        require(1 <= output["count"] <= 10, "unexpected pose count")
        return dict(files=files, output=output,
                    historical=dict(sdf_equal=output["sdf_sha256"] == case.EXPECTED_SDF))
    output = reader.check(*(dest/n for n in runtime.RUNS), config_sha256=config,
                          ligand_sha256=case.INPUTS["ligand.dms"], receptor_sha256=case.INPUTS["receptor.dms"])
    require(output["seed"] == case.SEED and 1 <= output["count"] <= output["num_pose"] == 10,
            "unexpected search or pose count")
    historical = dict(request_equal=output["request_sha256"] == HISTORICAL_REQUEST,
                      sdf_equal=output["sdf_sha256"] == case.EXPECTED_SDF)
    return dict(files=files, dock_usage=usage, output=output, historical=historical)


def run(package, inputs, dest, *, manifest_sha256, launcher_sha256, dock_sha256,
        receipt_sha256=None, record_streams=False):
    package, inputs, dest = (p.absolute() for p in (package, inputs, dest))
    for path in (package, inputs, dest):
        require(path == path.resolve() and not path.is_relative_to(runtime.stage.ROOT),
                "use separate physical paths outside the checkout")
    for other in (package, inputs):
        require(not dest.is_relative_to(other) and not other.is_relative_to(dest), "nested attempt")
    receipt = dest/"receipt.json"
    if receipt_sha256 is None:
        dest.mkdir(mode=0o700)
    pins = {"manifest.json": manifest_sha256, runtime.LAUNCHER: launcher_sha256, runtime.DOCK: dock_sha256}
    schema = "firstcold-real-v2" if record_streams else "firstcold-launch-v2"
    executables = {"profile_process"} if record_streams else set()
    record = dict(schema=schema, pins=pins, inputs=case.INPUTS, qualified=False, calls=[])
    step = "package"
    try:
        runtime.package_check(package, pins)
        step = "inputs"
        config = digest(case.configuration(case.inputs(inputs)))
        record.update(config=config)
        if receipt_sha256 is not None:
            raw = read(receipt)
            require(digest(raw) == receipt_sha256, "wrong receipt digest")
            old = json.loads(raw)
            require(old["schema"] == schema, "wrong invocation mode")
            check_tree(dest, {**old["files"], "receipt.json": receipt_sha256}, executables)
            record.update(cpu=old["cpu"], calls=old["calls"])
            require(type(record["cpu"]) is int and record["cpu"] >= 0, "wrong CPU")
            record.update(inspect(dest, package, record["calls"], config, record_streams))
            require(raw == encode(record), "inconsistent receipt")
            return receipt_sha256
        step = "recording" if record_streams else "launcher"
        affinity = os.sched_getaffinity(0)
        require(len(affinity) == 1, "bind one CPU before launch")
        record["cpu"] = next(iter(affinity))
        if record_streams:
            recorder = read(runtime.stage.ROOT/"bench/profile_process")
            require(digest(recorder) == RECORDER, "changed recorder")
            tool = dest/"profile_process"
            with tool.open("xb") as stream:
                stream.write(recorder)
            tool.chmod(0o700)
        for name in runtime.RUNS:
            step = name
            work = dest/name
            require(case.prepare_case(inputs, work)["config"] == config, "changed configuration")
            if record_streams:
                require(digest(read(tool)) == RECORDER, "changed recorder")
            launch(package, work, record["calls"], record_streams)
            call = record["calls"][-1]
            call["files"] = run_files(work, config, record_streams)
            runtime.write(dest/(name+".json"), call)
            runtime.package_check(package, pins)
        step = "readback"
        case.inputs(inputs)
        record.update(inspect(dest, package, record["calls"], config, record_streams))
        check_tree(dest, record["files"], executables)
        return runtime.write(receipt, record)
    except (Exception, KeyboardInterrupt) as exc:
        if receipt_sha256 is None:
            record.update(stage=step, error=type(exc).__name__)
            runtime.write(dest/"failure.json", record)
        raise


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-streams", action="store_true",
                        help="use the process recorder instead of the standard bin/ud2 launcher")
    for key in ("package", "inputs", "dest"):
        parser.add_argument(key, type=Path)
    for key in ("manifest", "launcher", "dock", "receipt"):
        parser.add_argument("--" + key + "-sha256", required=key != "receipt")
    print(run(**vars(parser.parse_args())))
