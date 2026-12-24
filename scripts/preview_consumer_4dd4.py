"""Transfer a checked 4dd4e122 build for private use. No release or proof gate."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys
import time


REVISION = "4dd4e122267340c59bb41161f76c50e94c2cbf4d"
EXPORT = "2df455abbf7bdf5a387c07bd00fdc9ce4d46313d08cd80aa224ee511383da93b"
NATIVE = "9110ad21809420410d4a6b2d38518f9f38d0fe85d0f552d4aa95849f82fc4013"
LIGAND = "ligand_ejm42_enriched.dms"
INPUTS = {
    LIGAND: "0e26f107538fa58980f4e34e4c5c5f548d8765d51c57536c5e928712d9e9f153",
    "receptor_enriched.dms": "c5833e9c3c19c22505c36c933b500a388a1872a00731fa9f176da734a6a0c7ee",
}
RUNTIME = {"rdkit": "2026.9.3", "pyyaml": "6.0.5", "numpy": "2.5.5", "pillow": "13.0.0"}
TOOLS = ("examples/tyk2/run.py", "scripts/preview_user.py")
EXEC = {"engine/bin/ud2", "engine/libexec/dock"}
SDF = "out/ligand_ejm42_enriched_1.sdf"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def read(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "expected separate regular files")
    return path.read_bytes()


def check_tree(root, files, executables):
    require(not root.is_symlink() and root.is_dir(), "invalid tree root")
    expected = set(files)
    for name in files:
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts, "unsafe inventory path")
        expected.update(str(p) for p in path.parents if p != Path("."))
    for path in root.rglob("*"):
        rel = str(path.relative_to(root))
        require(rel in expected and not path.is_symlink(), "extra or linked path")
        expected.remove(rel)
        if rel in files:
            require(sha256(read(path)).hexdigest() == files[rel], "different file contents")
            require(bool(path.stat().st_mode & 0o111) == (rel in executables), "wrong mode")
        else:
            require(path.is_dir(), "expected a directory")
    require(not expected, "missing files or directories")


def write_tree(out, contents):
    out.mkdir(mode=0o700)
    for name, raw in contents.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
        path.chmod(0o700 if name in EXEC else 0o600)


def package_manifest(files):
    hashes = {name.removeprefix("engine/"): token for name, token in files.items()
              if name.startswith("engine/") and name != "engine/manifest.json"}
    require(len(hashes) == 18 and EXEC <= files.keys(), "wrong runtime inventory")
    return encode(dict(build="rattle", qualified=False, scope="private-preview-4dd4", sha256=hashes))


def check_identity(info, files, export, worker=None):
    require(export == EXPORT and info["revision"] == REVISION and info["manifest"] == NATIVE
            and info["qualified"] is False and info["artifacts"] == 28 and info["programs"] == 8
            and files["engine/libexec/dock"] == info["dock"], "different build or source")
    if worker is not None:
        require(info["worker"] == worker, "unexpected worker")
    require(len(files) == 21 and set(TOOLS) <= files.keys()
            and files["engine/manifest.json"] == sha256(package_manifest(files)).hexdigest(),
            "wrong package scope or missing readers")


def transfer(bundle, pin):
    require(not bundle.is_symlink(), "linked transfer")
    raw = read(bundle / "transfer.json")
    require(sha256(raw).hexdigest() == pin, "wrong transfer digest")
    record = json.loads(raw)
    check_identity(record["readback"], record["files"], record["export"])
    check_tree(bundle, {**record["files"], "transfer.json": pin}, EXEC)
    return record


def prepare(selection, build, dest, *, compiler, bazel, receipt, worker, dock):
    # Only the trusted builder needs these helpers. The consumer has no checkout.
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts import preview_export, preview_readback
    from scripts.stage import HISTORICAL_MODULES as MODULES

    for root in (selection, build):
        require(not dest.resolve().is_relative_to(root.resolve()), "use a separate transfer directory")
    preview_export.verify(selection, EXPORT)
    info = preview_readback.readback(build, revision=REVISION, manifest=NATIVE, compiler=compiler,
                                     bazel=bazel, receipt=receipt)
    host = json.loads(read(selection / "manifest.json"))
    require(host["native_manifest"] == NATIVE and host["source"]["revision"] == REVISION,
            "wrong host and native pairing")
    names = MODULES | {"bin/ud2", "versions.env", "requirements.txt", "pipeline.py"}
    require(len(names) == 17, "review changed runtime selection")
    files = {"engine/" + name: host["host"][name] for name in names}
    files["engine/libexec/dock"] = dock
    for name in ("dock", "dock.verdict"):
        require(sha256(read(build / "records" / name)).hexdigest() == dock, "changed dock or verdict")
    package = package_manifest(files)
    files["engine/manifest.json"] = sha256(package).hexdigest()
    files.update((name, host["host"][name]) for name in TOOLS)
    check_identity(info, files, EXPORT, worker)
    contents = {"engine/" + name: read(selection / "host" / name) for name in names}
    contents.update((name, read(selection / "host" / name)) for name in TOOLS)
    contents["engine/libexec/dock"] = read(build / "records/dock")
    contents["engine/manifest.json"] = package
    contents["transfer.json"] = encode(dict(export=EXPORT, readback=info, files=files))
    pin = sha256(contents["transfer.json"]).hexdigest()
    write_tree(dest, contents)
    transfer(dest, pin)
    return pin


def compare(summary, view, files, sdf):
    poses = summary["poses"]
    require(summary["engine"] == files["engine/libexec/dock"]
            and summary["manifest"] == files["engine/manifest.json"]
            and summary["inputs"] == INPUTS and summary["rdkit"] == view["rdkit"]
            and view["schema"] == "preview-user-v1" and view["ligand_sha256"] == INPUTS[LIGAND]
            and view["num_pose"] == 3 and view["count"] == len(poses) == len(view["poses"])
            and 1 <= len(poses) <= 3 and summary["sdf"] == sdf == view["sdf_sha256"],
            "reader identity or pose count mismatch")
    scores = ("pose_score", "affinity_score", "binding_free_energy", "pose_inter",
              "pose_intra", "pose_penalty")
    for i, (a, b) in enumerate(zip(poses, view["poses"], strict=True)):
        require(a["index"] == i == b["index"] and
                all(math.isfinite(a[k]) and a[k] == b[k] for k in scores), "reader score mismatch")


def execute(out, label, cwd, args, timeout):
    command = [sys.executable, "-I", "-B", "-X", f"pycache_prefix={cwd / 'cache'}", *map(str, args)]
    record = dict(command=command, cwd=str(cwd), started=datetime.now(timezone.utc).isoformat())
    start = time.monotonic()
    try:
        with (out / (label + ".out")).open("xb") as stdout, (out / (label + ".err")).open("xb") as stderr:
            proc = subprocess.run(command, cwd=cwd, stdout=stdout, stderr=stderr, timeout=timeout,
                                  env={**os.environ, "PATH": "", "CUDA_VISIBLE_DEVICES": ""})
        record["exit"] = proc.returncode
        proc.check_returncode()
    finally:
        record["seconds"] = time.monotonic() - start
        (out / (label + ".json")).write_bytes(encode(record))


def run(bundle, data, out, transfer_pin):
    record = transfer(bundle, transfer_pin)
    require(not data.is_symlink(), "linked inputs")
    bundle, data, out = map(Path.resolve, (bundle, data, out))
    require(not out.is_relative_to(bundle) and not out.is_relative_to(data), "use a fresh work directory")
    require(sys.flags.isolated and sys.dont_write_bytecode and sys.prefix != sys.base_prefix
            and sys.version_info[:2] == (3, 12), "use a clean CPython 3.12 venv with -I -B")
    require({name: version(name) for name in RUNTIME} == RUNTIME, "different Python dependencies")
    check_tree(data, INPUTS, set())
    out.mkdir(mode=0o700)
    started = time.monotonic()
    work = out / "installed"
    files = record["files"]
    write_tree(work, {name: read(bundle / name) for name in files})
    check_tree(work, files, EXEC)
    install_seconds = time.monotonic() - started
    engine, search, direct = work / "engine", out / "search", out / "direct"
    execute(out, "demo", out, [work / TOOLS[0], engine, data, search,
                               "--manifest-sha256", files["engine/manifest.json"]], 300)
    check_tree(work, files, EXEC)
    first, second = search / "run-1", search / "run-2"
    config = read(first / "input.yaml")
    require(read(second / "input.yaml") == config, "different example settings")
    direct.mkdir()
    (direct / "input.yaml").write_bytes(config)
    execute(out, "cli", direct, [engine / "bin/ud2", "input.yaml"], 120)
    check_tree(work, files, EXEC)
    execute(out, "reader", out, [work / TOOLS[1], data / LIGAND, second / "out", direct / "out",
                                "--ligand-sha256", INPUTS[LIGAND], "--num-pose", "3"], 120)
    check_tree(work, files, EXEC)
    check_tree(data, INPUTS, set())
    summary = json.loads(read(search / "summary.json"))
    view = json.loads(read(out / "reader.out"))
    raw = read(first / SDF)
    for folder in (first, second, direct):
        require(read(folder / "input.yaml") == config and read(folder / SDF) == raw,
                "changed configuration or output")
    compare(summary, view, files, sha256(raw).hexdigest())
    result = dict(transfer=transfer_pin, qualified=False, engine=summary["engine"],
                  manifest=summary["manifest"], inputs=INPUTS, sdf=summary["sdf"],
                  poses=len(summary["poses"]), python=sys.version, packages=RUNTIME,
                  install_seconds=install_seconds, installed_bytes=sum((work / n).stat().st_size for n in files),
                  hashes={str(p.relative_to(out)): sha256(read(p)).hexdigest()
                          for p in out.rglob("*") if p.is_file()})
    report = encode(result)
    (out / "consumer.json").write_bytes(report)
    return sha256(report).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True, dest="action")
    stage = actions.add_parser("prepare")
    for key in ("selection", "build", "dest"):
        stage.add_argument(key, type=Path)
    for key in ("compiler", "bazel", "receipt", "worker", "dock"):
        stage.add_argument("--" + key, required=True)
    consume = actions.add_parser("run")
    for key in ("bundle", "data", "out"):
        consume.add_argument(key, type=Path)
    consume.add_argument("--transfer", required=True)
    args = vars(parser.parse_args())
    if args.pop("action") == "prepare":
        print(prepare(**args))
    else:
        print(run(args["bundle"], args["data"], args["out"], args["transfer"]))
