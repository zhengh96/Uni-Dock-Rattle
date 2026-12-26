"""Run the published TYK2 example after the public CPU preview smoke test."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

TOOL = "65408e51174afe31d9d3728fd8fd28b7cbf25d6d5bbcc14e0102eecfda4f16db"
DRIVERS = {
    "bench/community_input.py": "77e8cdaae3c58ff553e36764eeca6359268ae57207c694e4cbb800628ed95a63",
    "examples/tyk2/run.py": "a1402f093597570e206e12c859f2aa4f29d63f7679c01e85a7f94b3f822b267d",
}
UPSTREAM = "bd2c5a876ac95e2047f53b2faf5c34325614fa6e"
FIXTURE = "unidock/unidock_engine/test/data/ff_minimize/tyk2/"
INPUTS = {
    "ligand_ejm42_enriched.dms": "0e26f107538fa58980f4e34e4c5c5f548d8765d51c57536c5e928712d9e9f153",
    "receptor_enriched.dms": "c5833e9c3c19c22505c36c933b500a388a1872a00731fa9f176da734a6a0c7ee",
}
SDF = "224df08cc8c34bef4283f07d3871a20adf21233f615b0639940b4fb829172dff"
SCORES = [-4.155, -3.751, -0.661]
CPU = "unidock-rattle-0.1.0-linux-x86_64"
SRC = "Uni-Dock-Rattle-0.1.0"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    require(path.is_file() and not path.is_symlink(), "expected regular file " + path.name)
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(args):
    require(sys.version_info[:2] == (3, 12) and sys.flags.isolated and sys.dont_write_bytecode,
            "use python3.12 -IB")
    original = Path(__file__).resolve().with_name("rerun.py")
    require(digest(original) == TOOL, "wrong rerun.py")
    require(not args.attempt.is_symlink(), "linked attempt")
    root = args.attempt.resolve(strict=True)
    out = args.output.resolve()
    require(not out.is_relative_to(root) and not args.output.is_symlink(), "separate output required")
    verify = [sys.executable, "-IB", str(original), "verify", str(root), args.pin]
    subprocess.run(verify, timeout=90, check=True)
    base = json.loads((root / "report.json").read_bytes())
    for path, pin in DRIVERS.items():
        require(digest(root / SRC / path) == pin, "changed published script")
    if args.check:
        require(digest(out / "report.json") == args.check, "wrong TYK2 report")
    else:
        out.mkdir(mode=0o700)
        for folder in ("tmp", "home", "data"):
            (out / folder).mkdir()
    env = dict(PATH="", LC_ALL="C.UTF-8", HOME=str(out / "home"), TMPDIR=str(out / "tmp"),
               PIP_CONFIG_FILE=os.devnull, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")

    def execute(stage, command):
        print("Running", stage, flush=True)
        result = subprocess.run(command, cwd=out, env=env, timeout=240,
                                capture_output=True, stdin=subprocess.DEVNULL)
        if not args.check:
            for name, data in (("out", result.stdout), ("err", result.stderr),
                               ("exit", str(result.returncode).encode()+b"\n")):
                with (out / (stage + "." + name)).open("xb") as f:
                    f.write(data)
        require(result.returncode == 0, f"{stage} exited {result.returncode}")
        return result.stdout

    py = [str(out / "env/bin/python"), "-IB"]
    driver = py + ["scripts/bench/community_input.py"]
    if not args.check:
        for path in DRIVERS:
            dst = out / "scripts" / path
            dst.parent.mkdir(parents=True)
            shutil.copyfile(root / SRC / path, dst)
        execute("venv", [sys.executable, "-I", "-m", "venv", "env"])
        pip = py + ["-m", "pip", "--isolated", "--disable-pip-version-check", "--no-cache-dir"]
        execute("install", pip + ["install", "--no-index", "--find-links", str(root / "wheels"),
                                  "--only-binary=:all:", "--require-hashes", "-r", str(root / SRC / "requirements.lock")])
        execute("dependencies", pip + ["check"])
        for name in INPUTS:
            url = ("https://api.github.com/repos/dptech-corp/unidock-agent/contents/" +
                   FIXTURE + name + "?ref=" + UPSTREAM)
            execute(name, [shutil.which("curl") or "/usr/bin/curl", "-q", "-fsSL", "--proto", "=https",
                           "--proto-redir", "=https", "--connect-timeout", "10", "--max-time", "85",
                           "--retry", "1", "--max-filesize", "2097152", "-H", "Accept: application/vnd.github.raw+json",
                           "-o", "data/" + name, url])
    for folder, expected in (("scripts", DRIVERS), ("data", INPUTS)):
        files = {}
        for p in (out / folder).rglob("*"):
            require(not p.is_symlink(), "linked input")
            if not p.is_dir():
                files[str(p.relative_to(out / folder))] = digest(p)
        require(files == expected, "unexpected " + folder)
    if args.check:
        receipt = json.loads((out / "report.json").read_bytes())["receipt_sha256"]
    else:
        receipt = execute("search", driver + ["run", str(root / CPU), "data", "example",
                         "--manifest-sha256", base["manifest_sha256"]]).decode().splitlines()[-1]
    require(digest(out / "example/receipt.json") == receipt, "receipt mismatch")
    summary = json.loads(execute("reader", driver + ["verify", "example", receipt]))
    paths = [out / f"example/search/run-{i}/out/ligand_ejm42_enriched_1.sdf" for i in (1, 2)]
    require(not paths[0].samefile(paths[1]), "duplicate output")
    digests = [digest(p) for p in paths]
    scores = [p["pose_score"] for p in summary["poses"]]
    require(digests == [SDF, SDF] and summary["sdf"] == SDF and scores == SCORES, "reference mismatch")
    require(summary["engine"] == base["engine_sha256"] and summary["manifest"] == base["manifest_sha256"]
            and summary["inputs"] == INPUTS and summary["rdkit"] == base["rdkit"], "identity mismatch")
    subprocess.run(verify, timeout=90, check=True)
    record = dict(scope="public TYK2 example only", extension_sha256=digest(Path(__file__)),
                  original_report_sha256=args.pin, scripts_sha256=DRIVERS, upstream=UPSTREAM,
                  inputs_sha256=INPUTS, manifest_sha256=summary["manifest"], engine_sha256=summary["engine"],
                  receipt_sha256=receipt, sdf_sha256=digests, poses_per_run=len(scores),
                  scores=scores, rdkit=summary["rdkit"])
    raw = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if args.check:
        require((out / "report.json").read_bytes() == raw, "report mismatch")
    else:
        with (out / "report.json").open("xb") as stream:
            stream.write(raw)
    print("TYK2_REPORT_SHA256", digest(out / "report.json"))


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("attempt", type=Path)
    cli.add_argument("pin")
    cli.add_argument("output", type=Path)
    cli.add_argument("--check", metavar="TYK2_REPORT_SHA256")
    try:
        main(cli.parse_args())
    except (ValueError, KeyError, OSError, IndexError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
