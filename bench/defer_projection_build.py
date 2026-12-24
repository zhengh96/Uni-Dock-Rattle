"""Replay pinned Rattle actions in private copies, with completed read-only dependencies."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

from bench import defer_projection_native as native


def commands(directory):
    steps = []
    for key in native.PHASES:
        args = json.loads((directory / (key + ".argv")).read_bytes())
        args[args.index("--threads") + 1] = "1"
        steps.append(args)
    if native._digest(steps) != native.ACTIONS:
        raise ValueError("wrong Rattle actions")
    return steps


def prepare(root, arm, dependencies):
    """Use a clean source checkout and a separate location for every new product."""
    root.mkdir(mode=0o700)
    project, records = root / "project", root / "observed"
    records.mkdir()
    for crate in native.CRATES:
        shutil.copytree(Path(__file__).resolve().parents[1] / crate, project / crate)
    if arm != "plain":
        native.overlay.instrument(project / "physics/src", root / "overlay",
                                  "defer" if arm == "candidate" else arm,
                                  audit=arm != "candidate")
        for path in (root / "overlay").iterdir():
            shutil.copyfile(path, project / "physics/src" / path.name)
    (records / "sources.json").write_text(json.dumps(native.sources(project)))
    native.check_sources(root, arm)
    for crate in ("physics", "dock"):
        (project / native.BIN / crate).mkdir(parents=True)
    for location in [Path("external"), *(native.BIN / d for d in ("external", "kernel", "gaussian"))]:
        (project / location).symlink_to((dependencies / location).resolve(strict=True))
    compiler = project / native.BIN / "external/rattle+/rattle"
    if sha256(compiler.read_bytes()).hexdigest() != native.COMPILER:
        raise ValueError("wrong Rattle compiler")
    (records / "compiler.sha256").write_text(native.COMPILER + "\n")


def build(root, arm, steps):
    project, records = root / "project", root / "observed"
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="")
    for var in ("HOME", "TMPDIR", "ANTT_CACHE_DIR"):
        (root / var).mkdir()
        env[var] = str((root / var).resolve())
    for key, args in zip(native.PHASES, steps, strict=True):
        product = project / args[args.index("--output") + 1]
        if product.exists():
            raise FileExistsError(product)
        (records / (key + ".argv")).write_text(json.dumps(args) + "\n")
        with (records / (key + ".log")).open("xb") as log:
            subprocess.run(args, cwd=project, env=env, stdin=subprocess.DEVNULL,
                           stdout=log, stderr=subprocess.STDOUT, timeout=1680, check=True)
        if not product.stat().st_size:
            raise ValueError(f"empty {key}")
        (records / (key + ".sha256")).write_text(sha256(product.read_bytes()).hexdigest() + "\n")
    (root / "exit").write_text("0\n")
    return native.receipt(root, arm)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("actions", type=Path, help="directory of ten JSON argument lists")
    parser.add_argument("dependencies", type=Path, help="completed Rattle execroot")
    parser.add_argument("dest", type=Path)
    options = parser.parse_args()
    steps = commands(options.actions)
    options.dest.mkdir(mode=0o700)
    for arm in native.ARMS:
        root = options.dest / arm
        prepare(root, arm, options.dependencies)
        print(arm, build(root, arm, steps)["dock-verdict"], flush=True)
