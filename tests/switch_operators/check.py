"""Check the switch and surface-distance contracts against the physics tactic."""

import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def main():
    checker = Path(os.environ.get("ANTT", ROOT.parent / "toolchain/rattle/build/cargo/release/antt"))
    stage = runpy.run_path(str(HERE.parent / "repulsion_operators/check.py"))["stage"]
    with tempfile.TemporaryDirectory(dir=HERE.parent, prefix=".switch-operators-") as local:
        project = Path(local)
        stage(project)
        manifest = project / "antt-project.json"
        manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "name": "SwitchOperators"}))
        shutil.copyfile(HERE / "Lib.antt", project / "src/Lib.antt")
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
        raise ValueError("unchecked operator dependency")
    checked = {d["name"]: set(d["depends_on"]) for d in report["declarations"]
               if d["status"] == "admitted" and d["kernel_checked"]}
    difference = {"SwitchOperators.Difference", "RattleSep.Proofs.Floats.rounded_same"}
    switch = difference | {"SwitchOperators.Quotient", "RattleTyping.Scalars.Compared"}
    required = {
        "cast": {"RattleTyping.Scalars.converted"},
        "Number": {"RattleTyping.Scalars.InRange"},
        "lowered": {"CoreSpec.Numbers.F64.Operators.IsDifference", "CoreSpec.Numbers.F64.Operators.IsQuotient"},
        "surface_gap": difference | {"Physics.diff"},
        "pocket_axis": difference | {"CoreSpec.Numbers.F64.Operators.IsSum",
                                     "RattleTyping.Scalars.Compared", "Physics.pocket_axis"},
        "descending_value": switch | {"Physics.response"},
        "descending_slope": switch | {"Physics.slope"},
        "edges": {"Physics.response", "Physics.slope"},
    }
    for goal, dependencies in required.items():
        if not dependencies <= checked.get(goal, set()):
            raise ValueError(f"unchecked goal or missing switch dependencies for {goal}")


if __name__ == "__main__":
    main()
