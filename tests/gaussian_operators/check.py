"""Check the Gaussian operator goals against the crate's own tactic."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def main():
    checker = Path(os.environ.get("ANTT", ROOT.parent / "toolchain/rattle/build/cargo/release/antt"))
    with tempfile.TemporaryDirectory(dir=HERE.parent, prefix=".gaussian-operators-") as local:
        project = Path(local)
        for source in HERE.rglob("antt-project.json"):
            destination = project / source.relative_to(HERE)
            destination.parent.mkdir(exist_ok=True)
            shutil.copyfile(source, destination)
        shutil.copytree(HERE / "src", project / "src")
        # Bazel admits only .antt files in proofs/. Use an isolated project
        # for the verbatim proof files, leaving their native package unchanged.
        shutil.copytree(ROOT / "gaussian/proofs", project / "proofs/src")
        result = subprocess.run([checker.resolve(), "report", "--no-cache", "src/Lib.antt"],
                                cwd=project, text=True, stdout=subprocess.PIPE, timeout=600)
    sys.stdout.write(result.stdout)
    result.check_returncode()
    report = json.loads(result.stdout)
    trust = report["trust"]
    if (report["verdict"] != "accepted" or report["caught"] or any(report["holes"].values())
            or trust["assumed"] or trust["on_trust"] or trust["on_trust_elsewhere"]
            or set(trust["native_extensions"]) != {"nat", "char", "string"}):
        raise ValueError("unexpected checker verdict or trust assumptions")
    if not all(m["elaborated_this_run"] and m["kernel_checked"] for m in report["modules"]):
        raise ValueError("unchecked Gaussian operator dependency")
    checked = {d["name"] for d in report["declarations"]
               if d["status"] == "admitted" and d["kernel_checked"]}
    if not {"component", "Gaussian", "range_matters", "bits_matter"} <= checked:
        raise ValueError("missing Gaussian operator proof")


if __name__ == "__main__":
    main()
