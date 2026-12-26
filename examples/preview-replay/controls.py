"""Check expected rejection sites on scratch copies. Never start a search or install."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CPU = "unidock-rattle-0.1.0-linux-x86_64"
SRC = "Uni-Dock-Rattle-0.1.0"
TOOL = Path(__file__).resolve().with_name("rerun.py")


def expect(label, root, pin, message=None):
    p = subprocess.run([sys.executable, "-IB", str(TOOL), "verify", str(root), pin],
                       timeout=45, capture_output=True, text=True)
    if message is None:
        if p.returncode or p.stdout.strip() != "VERIFIED_SHA256 " + pin:
            raise RuntimeError("positive control failed: " + label)
    elif p.returncode != 2 or "error: " + message not in p.stderr or p.stdout:
        raise RuntimeError("wrong rejection: " + label)
    print(label, p.returncode, message or "accepted")


def main(source, pin):
    expect("untouched", source, pin)
    expect("bad report pin", source, "0" * 64, "SHA-256 mismatch for report.json")
    with tempfile.TemporaryDirectory(dir=source.parent) as tmp:
        copy = Path(tmp)
        for directory in [CPU, SRC, "result", "wheels"]:
            shutil.copytree(source / directory, copy / directory, symlinks=True)
        for path in [source / "report.json", *source.glob("*.tar.gz")]:
            shutil.copyfile(path, copy / path.name)
        expect("scratch copy", copy, pin)
        for name, path, reason in [
            ("asset", copy / (CPU + ".tar.gz"), "SHA-256 mismatch for " + CPU + ".tar.gz"),
            ("wheel", next((copy / "wheels").glob("*.whl")), "wheel inventory"),
            ("manifest", copy / CPU / "manifest.json", "SHA-256 mismatch for manifest.json"),
            ("engine", copy / CPU / "libexec/dock", "SHA-256 mismatch for dock"),
            ("example", copy / SRC / "examples/portable/run.py", "SHA-256 mismatch for run.py"),
            ("receipt", copy / "result/receipt.json", "SHA-256 mismatch for receipt.json"),
            ("changed SDF", copy / "result/run-2/out/propane_1.sdf", "result inventory"),
        ]:
            with path.open("ab") as out:
                out.write(b"X")
            expect(name, copy, pin, reason)
            shutil.copyfile(source / path.relative_to(copy), path)
        a, b = [copy / f"result/run-{i}/out/propane_1.sdf" for i in (1, 2)]
        b.unlink()
        b.hardlink_to(a)
        expect("same-inode SDF", copy, pin, "duplicate output inode")
    expect("original after controls", source, pin)
    print("controls_sha256", hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("report_sha256")
    args = cli.parse_args()
    main(args.directory.absolute(), args.report_sha256)
