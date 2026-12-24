"""Check the physics proof rules on both arms and on the two pair calls."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
GAUSSIAN = HERE.parent / "gaussian_operators"


def stage(project):
    # Use the existing Gaussian trace and both crates' proof sources verbatim.
    shutil.copytree(GAUSSIAN / "core", project / "core")
    (project / "src").mkdir()
    shutil.copyfile(GAUSSIAN / "src/Lib.antt", project / "src/GaussianGoals.antt")
    shutil.copyfile(HERE / "Lib.antt", project / "src/Lib.antt")
    manifest = json.loads((GAUSSIAN / "antt-project.json").read_text())
    manifest["name"] = "RepulsionOperators"
    mounts = manifest["mounts"]
    mounts["RattleLanguage"] = "../../../toolchain/rattle/logic/semantics/language"
    mounts["Rattle.physics.specs"] = "../../physics"
    for crate in ("gaussian", "physics"):
        proofs = f"Rattle.{crate}.crate.proofs"
        folder = f"{crate}-proofs"
        mounts[proofs] = folder
        shutil.copytree(ROOT / crate / "proofs", project / folder / "src")
        config = json.loads((GAUSSIAN / "proofs/antt-project.json").read_text())
        config["name"] = crate + "Proofs"
        del config["mounts"]["Rattle.gaussian.crate.proofs"]
        config["mounts"][proofs] = "."
        (project / folder / "antt-project.json").write_text(json.dumps(config))
    (project / "antt-project.json").write_text(json.dumps(manifest))


def main():
    checker = Path(os.environ.get("ANTT", ROOT.parent / "toolchain/rattle/build/cargo/release/antt"))
    with tempfile.TemporaryDirectory(dir=HERE.parent, prefix=".repulsion-operators-") as local:
        project = Path(local)
        stage(project)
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
    if not {"CoreSpec.Numbers.F64.Operators.IsSum", "RattleSep.Proofs.Floats.rounded_same",
            "Physics.accumulate"} <= checked.get("accumulator", set()):
        raise ValueError("the default tactic must eliminate both implicit operand roundings")
    if not {"gap_branch", "Repulsion", "Pair", "signed_zero", "unordered",
            "negative", "nan_else", "wrong_inputs"} <= checked.keys():
        raise ValueError("missing repulsion operator proof")
    if not {"CoreSpec.Numbers.F64.Operators.IsProduct", "CoreSpec.Numbers.F64.Operators.IsSum",
            "RattleSep.Proofs.Floats.rounded_same", "RattleTyping.Scalars.Compared"} <= checked["Repulsion"]:
        raise ValueError("repulsion no longer uses the pinned operators or rounding lemma")
    if not {"CoreSpec.Numbers.Elementary.Near64", "RepulsionOperators.GaussianGoals.Gaussian",
            "RepulsionOperators.Repulsion"} <= checked["Pair"]:
        raise ValueError("pair no longer depends on both proofs and the exponential contract")


if __name__ == "__main__":
    main()
