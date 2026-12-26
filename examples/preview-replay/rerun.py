"""Install the pinned Linux CPU preview and rerun the public synthetic search."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import tarfile

TAG = "v0.1.0-cpu-preview"
BASE = "https://github.com/zhengh96/Uni-Dock-Rattle/releases/download/" + TAG + "/"
CPU = "unidock-rattle-0.1.0-linux-x86_64"
SRC = "Uni-Dock-Rattle-0.1.0"
ASSETS = {
    CPU + ".tar.gz": "fe006ad26eb647259638ed9a035143edbf2633c5ea73ed7a93118ed1b3391a5c",
    SRC + "-source-final2.tar.gz": "3a7edebb2ca6249e0ffb557472266120c2541dd8abb308ae6b9fbab5a100736f",
}
API = "https://api.github.com/repos/zhengh96/Uni-Dock-Rattle/releases/assets/"
ASSET_IDS = {CPU + ".tar.gz": "936216913", SRC + "-source-final2.tar.gz": "936249025"}
MANIFEST = "9dcab3015622a81fd8cb0ab2afea34c79ac5de92ebc35b38dd37e307330e93f2"
ENGINE = "1c434c382186dc70e652f85a5486ee06e02d83c159072b186b22274768dafc35"
LOCK = "9aa2c39a7f5a73fd907352d3d378435d97aa2ad71404fdd92f86b44dfeb014b9"
DRIVER = "dca6e063b13a2ad3386f5e1d26a8d63a0b4da4fcc183ff008d82489b86ce2a91"
CHECKER = "a1402f093597570e206e12c859f2aa4f29d63f7679c01e85a7f94b3f822b267d"
READER = "0f5ca0d21fd703968df6d1367b8d8573103e6c5c6055e23c43767a031a7ed4ce"
REFERENCE_SDF = "0fd55e8f1c20808cf15dbb3980ff94d0310dd0c95f4e977f4739b9142ec6d95d"
VERSION = "0.4.8 (Uni-Dock-Rattle 0.1.0, UD2-compatible interface)"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    require(path.is_file() and not path.is_symlink(), "expected regular file " + path.name)
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(path, expected):
    require(digest(path) == expected, "SHA-256 mismatch for " + path.name)


def inventory(root):
    require(root.is_dir() and not root.is_symlink(), "expected regular directory")
    files = {}
    for p in root.rglob("*"):
        require(not p.is_symlink(), "linked entry")
        if not p.is_dir():
            files[p.relative_to(root).as_posix()] = digest(p)
    return files


def software(root):
    for name, pin in ASSETS.items():
        check(root / name, pin)
    pkg, src = root / CPU, root / SRC
    check(pkg / "manifest.json", MANIFEST)
    manifest = json.loads((pkg / "manifest.json").read_bytes())
    require(manifest["build"] == "rattle" and len(manifest["sha256"]) == 25, "package identity")
    check(pkg / "libexec/dock", ENGINE)
    require(inventory(pkg) == {**manifest["sha256"], "manifest.json": MANIFEST}, "package inventory")
    require(os.access(pkg / "libexec/dock", os.X_OK), "executable file system required")
    check(src / "requirements.lock", LOCK)
    check(src / "examples/portable/run.py", DRIVER)
    check(src / "examples/portable/check.py", READER)
    check(src / "examples/tyk2/run.py", CHECKER)


def evidence(root, pin):
    software(root)
    wheels = inventory(root / "wheels")
    lock = (root / SRC / "requirements.lock").read_text().splitlines()
    expected = [row.split("--hash=sha256:")[1] for row in lock if "--hash=sha256:" in row]
    require(len(wheels) == 4 and all(name.endswith(".whl") for name in wheels) and
            sorted(wheels.values()) == sorted(expected), "wheel inventory")
    result = root / "result"
    check(result / "receipt.json", pin)
    saved = json.loads((result / "receipt.json").read_bytes())
    require((saved["manifest"], saved["engine"], saved["driver"], saved["checker"]) ==
            (MANIFEST, ENGINE, DRIVER, CHECKER), "receipt identity")
    require(inventory(result) == {**saved["files"], "receipt.json": pin}, "result inventory")
    sdfs = [result / f"run-{i}/out/propane_1.sdf" for i in (1, 2)]
    require(not sdfs[0].samefile(sdfs[1]), "duplicate output inode")
    for p in sdfs:
        check(p, REFERENCE_SDF)
    require(len(saved["poses"]) == 3, "unexpected pose count")
    return dict(scope="public CPU preview, synthetic propane only", tag=TAG,
                tool_sha256=digest(Path(__file__)), assets_sha256=ASSETS, manifest_sha256=MANIFEST,
                engine_sha256=ENGINE, runtime_lock_sha256=LOCK, wheels_sha256=wheels,
                cli=VERSION, receipt_sha256=pin,
                sdf_sha256=[digest(p) for p in sdfs], scores=[p["pose_score"] for p in saved["poses"]],
                rdkit=saved["rdkit"], sqlite=saved["sqlite"])


def run(root):
    require(platform.system() == "Linux" and platform.machine() == "x86_64" and
            "avx2" in Path("/proc/cpuinfo").read_text().split(), "Linux x86-64 AVX2 required")
    require(platform.python_implementation() == "CPython" and sys.version_info[:2] == (3, 12)
            and hasattr(sqlite3.Connection, "serialize"), "need CPython 3.12 with SQLite serialize")
    root.mkdir(mode=0o700)
    (root / "home").mkdir()
    (root / "tmp").mkdir()
    env = dict(PATH=os.environ["PATH"], HOME=str(root / "home"), TMPDIR=str(root / "tmp"),
               PIP_CONFIG_FILE=os.devnull, LC_ALL="C.UTF-8", CUDA_VISIBLE_DEVICES="",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def execute(stage, *cmd, empty_path=False, allow_download_retry=False):
        print("Running", stage, flush=True)
        with (root / (stage + ".log")).open("xb") as log:
            proc = subprocess.run(cmd, cwd=root, env={**env, "PATH": ""} if empty_path else env,
                                  timeout=420, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log)
            log.write(proc.stdout)
        if allow_download_retry and proc.returncode in (6, 7, 18, 22, 28, 35, 52, 55, 56, 92):
            print(stage, "curl exit", proc.returncode, "trying GitHub asset API", flush=True)
            return None
        require(proc.returncode == 0, f"{stage} exited {proc.returncode}, see {stage}.log")
        return proc.stdout

    for name, pin in ASSETS.items():
        curl = ["curl", "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
                "--connect-timeout", "10", "--max-time", "45"]
        status = execute("download-" + name, *curl, "-o", name, BASE + name, allow_download_retry=True)
        if status is None:
            (root / name).unlink(missing_ok=True)
            execute("asset-" + name, *curl, "-H", "Accept: application/octet-stream",
                    "--retry", "1", "-o", name, API + ASSET_IDS[name])
        check(root / name, pin)
        prefix = CPU if name.startswith(CPU) else SRC
        with tarfile.open(root / name, "r:gz") as archive:
            for entry in archive:
                parts = Path(entry.name).parts
                require((entry.isfile() or entry.isdir()) and parts and parts[0] == prefix
                        and ".." not in parts, "unexpected archive member")
            archive.extractall(root, filter="data")
    software(root)
    execute("venv", sys.executable, "-I", "-m", "venv", "env")
    py = [str(root / "env/bin/python"), "-I", "-B"]
    pip = py + ["-m", "pip", "--isolated", "--disable-pip-version-check", "--no-cache-dir"]
    execute("wheels", *pip, "download", "--index-url", "https://pypi.org/simple", "--timeout", "25",
            "--retries", "1", "--only-binary=:all:", "--require-hashes", "-r", SRC + "/requirements.lock",
            "--dest", "wheels")
    execute("install", *pip, "install", "--no-index", "--find-links=wheels", "--only-binary=:all:",
            "--require-hashes", "-r", SRC + "/requirements.lock")
    execute("dependencies", *pip, "check")
    packages = execute("versions", *pip, "freeze", "--all").decode().splitlines()
    require(len(packages) == 5 and all("==" in s and "/" not in s for s in packages),
            "unexpected installed distributions")
    version = execute("version", *py, CPU + "/bin/ud2", "--version", empty_path=True)
    require(version.decode().strip() == VERSION, "CLI version")
    example = SRC + "/examples/portable/"
    pin = execute("search", *py, example + "run.py", "run", CPU, "result",
                  "--manifest-sha256", MANIFEST, empty_path=True).decode().strip()
    check(root / "result/receipt.json", pin)
    raw = execute("reader", *py, example + "check.py", CPU, "result", "--manifest-sha256", MANIFEST,
                  "--receipt-sha256", pin, empty_path=True)
    require(raw == (root / "result/receipt.json").read_bytes(), "public reader output")
    report = dict(evidence(root, pin), utc=datetime.datetime.now(datetime.UTC).isoformat(),
                  python=platform.python_version(), libc=platform.libc_ver(), packages=packages)
    with (root / "report.json").open("x") as f:
        json.dump(report, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print("REPORT_SHA256", digest(root / "report.json"))


def verify(root, expected):
    check(root / "report.json", expected)
    report = json.loads((root / "report.json").read_bytes())
    for key, value in evidence(root, report["receipt_sha256"]).items():
        require(report[key] == value, "report mismatch " + key)
    print("VERIFIED_SHA256", expected)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("run").add_argument("directory", type=Path)
    reader = commands.add_parser("verify")
    reader.add_argument("directory", type=Path)
    reader.add_argument("report_sha256")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        require(not args.directory.is_symlink(), "linked root")
        if args.action == "run":
            run(args.directory.absolute())
        else:
            verify(args.directory.absolute(), args.report_sha256)
    except (OSError, ValueError, KeyError, tarfile.TarError, subprocess.SubprocessError) as error:
        cli.error(str(error))
