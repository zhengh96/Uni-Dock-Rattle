"""Verify the extra Rattle header and audit ClosedFilterJoin in a disposable project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from scripts import gradient_binding as native
from scripts.proof_audit import CHECKER, ROOT, SEMANTIC_KINDS, MUTATIONS as ALL_MUTATIONS


SOURCE = native.SOURCE
PROOF = ROOT / "roundoff/src/ClosedFilterJoin.antt"
MODULE = "DockRoundoff.ClosedFilterJoin"
REGISTER = "pub mod ClosedFilterJoin"
MUTATIONS = tuple(row for row in ALL_MUTATIONS if row[1].startswith(MODULE + "."))
CONTROLS = tuple((target.rsplit(".", 1)[1], old, new) for _, target, old, new in MUTATIONS)


def verify(source, proof):
    if native.generate(source) != native.MODULE.read_text():
        raise ValueError("stale generated native contracts")
    header = native.extract(native.code_only(source), "below", "sum threshold", "bool", [None])
    if (proof.splitlines().count("use Physics as specs") != 1
            or proof.count("\n" + header + "\n\n") != 1):
        raise ValueError("stale strict comparison contract")
    for name, old, new in CONTROLS:
        if proof.count(old) != 1 or old == new or proof.count(f"pub {name} :") != 1:
            raise ValueError(f"ambiguous control for {name}")


def registration(lib):
    if lib.splitlines().count(REGISTER) != 1 or len(CONTROLS) != 7:
        raise ValueError("missing or ambiguous closed filter registration")


def verdict(info, code, target):
    trust = info["trust"]
    if (info["module"] != MODULE or info["caught"] or info["stopped"]
            or not info["elaborated_this_run"] or info["reused_declarations"]
            or any(info["holes"].values()) or trust["assumed"] or trust["on_trust"]
            or trust["on_trust_elsewhere"] or trust["cached_with_natives"]
            or trust["native_extensions"] != ["nat"]):
        raise ValueError("incomplete verification or unexpected trust")
    if not info["modules"] or any(
            not m["elaborated_this_run"] or m["reused_declarations"] or not m["kernel_checked"]
            or m["verdict"] != "accepted" for m in info["modules"]):
        raise ValueError("missing or unchecked dependency")
    declarations = info["declarations"]
    if not target:
        wanted = {"predicates", "prefix", "ordered", "replayed", "example", "short", "nonempty",
                  *(name for name, _, _ in CONTROLS)}
        if (code != 0 or info["verdict"] != "accepted"
                or not wanted <= {d["name"] for d in declarations}
                or any(d["status"] != "admitted" or not d["kernel_checked"] for d in declarations)):
            raise ValueError("missing positive result")
        return f"{len(declarations)} admitted, {len(info['modules'])} imports"
    failures = [d for d in declarations if d["name"] == target and d["status"] == "rejected"
                and not d["depends_on_unadmitted"] and d["errors"]]
    if (code != 1 or info["verdict"] != "rejected:user" or len(failures) != 1
            or failures[0]["errors"][0]["kind"] not in SEMANTIC_KINDS):
        raise ValueError(f"missing direct semantic rejection of {target}")
    return failures[0]["errors"][0]["kind"]


def check(out):
    source = SOURCE.read_text()
    proof = PROOF.read_text()
    verify(source, proof)
    registration((PROOF.parent / "Lib.antt").read_text())
    if out is None:
        return
    out = out.resolve()
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".closed-join-") as folder:
        project = Path(folder)
        shutil.copy(ROOT / "roundoff/antt-project.json", project)
        shutil.copytree(PROOF.parent, project / "src")
        entry = Path("src") / PROOF.name
        for target, old, new in [("", "", ""), *CONTROLS]:
            tag = target or "accepted"
            text = proof.replace(old, new) if old else proof
            (project / entry).write_text(text)
            (out / f"{tag}.antt").write_text(text)
            with (out / f"{tag}.json").open("xb") as raw, (out / f"{tag}.err").open("xb") as err:
                run = subprocess.run(
                    [CHECKER, "report", "--no-cache", "--allow-native-ext", "nat", entry],
                    cwd=project, stdout=raw, stderr=err, timeout=180)
            (out / f"{tag}.exit").write_text(f"{run.returncode}\n")
            result = verdict(json.loads((out / f"{tag}.json").read_text()), run.returncode, target)
            print(tag, hashlib.sha256(text.encode()).hexdigest(), result, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, nargs="?", help="new directory for no-cache proof reports")
    check(parser.parse_args().out)
