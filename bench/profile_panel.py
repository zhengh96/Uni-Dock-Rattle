"""Collect uncredited CPU-clock profiles through the actual YAML docking interface."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

import yaml

from bench.run import collect, config, digest, save

SYSTEMS = ("1G9V", "1S19", "2BSM")
SEED = 1234567
ROOT = Path(__file__).resolve().parents[1]


def compare(plain, sampled):
    for name in ("request", "response", "sdf"):
        if not plain[name] or sampled[name] != plain[name]:
            raise ValueError(f"changed or empty {name}")
    return plain


def seal(case, records):
    identity = case / "sampled/records.json.identity.json"
    info = json.loads(identity.read_text())
    if (info["schema"] != "cpu-sample-identity-v1" or info["pid"] != records["pid"]
            or info["binary_sha256"] != records["binary"]
            or info["raw_sha256"] != digest(case / "sampled/cpu.bin")):
        raise ValueError("inconsistent CPU stream identity")
    save(dict(identity=digest(identity), comparison=digest(case / "comparison.json"),
              workload=digest(case / "workload.json")), case / "recording.json")


def run(case, mode, cfg, dest):
    work = case / mode
    work.mkdir()
    (work / "input.yaml").write_text(yaml.safe_dump(cfg))
    env = dict(os.environ, PANEL_BINARY=str(dest / "dock"), PANEL_MODE=mode,
               PANEL_COLLECTOR=str(dest / "collector"), PANEL_DECODER=str(dest / "decoder.py"))
    start = time.monotonic_ns()
    with (work / "dispatcher.log").open("x") as out:
        subprocess.run([sys.executable, "-I", "-c",
            "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
            "from ud2.cli import main; "
            "raise SystemExit(main(['input.yaml'],binary=Path(sys.argv[2])))",
            ROOT, ROOT / "bench/profile_process"], cwd=work, env=env, stdout=out,
            stderr=subprocess.STDOUT, check=True, timeout=1900)
    elapsed = time.monotonic_ns() - start
    result = collect(work)
    if result["ligands"] != 1 or not 1 <= result["records"] <= cfg["Advanced"]["num_pose"]:
        raise ValueError("unexpected docking output")
    summary = {"sdf": result["outputs"], "wall_ns": elapsed}
    for name in ("request", "response"):
        if not (work / name).stat().st_size:
            raise ValueError(f"empty {name}")
        summary[name] = digest(work / name)
    return summary


def profile(binary, decoder, collector, inputs, dest):
    affinity = sorted(os.sched_getaffinity(0))
    if len(affinity) != 1:
        raise ValueError("pin the process to one logical CPU")
    dest.mkdir(parents=True)
    for source, target in [(binary, "dock"), (collector, "collector"), (decoder, "decoder.py")]:
        shutil.copy2(source, dest / target)
    artifacts = {key: digest(dest / key) for key in ("dock", "collector", "decoder.py")}
    for name in SYSTEMS:
        case = dest / name
        case.mkdir()
        source = inputs / "Astex" / name
        files = {key: digest(source / key) for key in ("ligand.dms", "receptor.dms", "grid.json")}
        cfg = config(source, SEED)
        job = dict(artifacts=artifacts, seed=SEED, affinity=affinity, platform=platform.platform(),
                   system=name, inputs=files, config=cfg, collector_hz=997,
                   wrapper=digest(ROOT / "bench/profile_process"), protocol=digest(Path(__file__)))
        save(job, case / "workload.json")
        plain = run(case, "plain", cfg, dest)
        sampled = run(case, "sampled", cfg, dest)
        compare(plain, sampled)
        if any(digest(source / key) != h for key, h in files.items()) or any(
                digest(dest / key) != h for key, h in artifacts.items()):
            raise ValueError("inputs or software changed while sampling")
        records = case / "sampled/records.json"
        profile = json.loads(records.read_text())
        if (profile["binary"] != artifacts["dock"] or profile["lost"] or not profile["samples"]
                or profile["frequency_hz"] != 997):
            raise ValueError("missing or mismatched CPU events")
        save(dict(plain=plain, sampled=sampled), case / "comparison.json")
        seal(case, profile)

        def artifact(path):
            return dict(path=path, sha256=digest(dest / path))

        report = dict(schema="cpu-coverage-v1", samples=digest(records), binary=artifact("dock"),
                      collector=artifact("collector"), workload=artifact(name + "/recording.json"),
                      raw=artifact(name + "/sampled/cpu.bin"), verification=None)
        save(report, dest / (name + ".json"))
        print(name, len(profile["samples"]), "samples", plain["request"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ("binary", "decoder", "collector", "inputs", "dest"):
        parser.add_argument(field, type=lambda name: Path(name).resolve())
    profile(**vars(parser.parse_args()))
