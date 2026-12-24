"""Run the pair theorem and a separate project of deliberately incorrect bindings."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from scripts.pair_binding import MODULE, ROOT, SOURCE, generate


THEOREM = MODULE.with_name("PairBinding.antt")
PROJECT = ROOT / "roundoff/antt-project.json"


def changed(source, before, after):
    if before == after or source.count(before) != 1:
        raise ValueError(f"expected one mutation site for {before!r}")
    return source.replace(before, after)


def variants():
    native = SOURCE.read_text()
    endpoint = THEOREM.read_text()
    # Isolate the converse implication so no later theorem depends on a bad premise.
    converse = endpoint.split("abbrev pub Guarantees", 1)[0]
    call = "add_repulsion(d, w, g.6, g.7)"
    wrong = changed(native, call, "add_repulsion(d, a, g.6, g.7)")
    # Also change the promises, so the two calls agree with the wrong contract.
    shared = wrong
    for index, part in enumerate(("repulsion", "rep_energy", "rep_slope")):
        prefix = f"specs.same result.1.{index} (specs.{part} d "
        shared = changed(shared, prefix + "w", prefix + "a")
    return {
        "ReverseCall": ("from_calls", generate(changed(native, call, "add_repulsion(d, w, g.7, g.6)"))),
        "WrongWeight": ("from_calls", generate(wrong)),
        "WrongGaussian": ("from_calls", generate(changed(native, "gaussian_pair(d, a, b)",
                                                      "gaussian_pair(d, b, a)"))),
        "WrongClause": ("from_calls", generate(changed(native, "rep_energy d w result.0.6",
                                                      "rep_energy d w result.0.7"))),
        "WrongWitness": ("from_calls", generate(changed(native, "Elementary.exp result.0.1) result.0.3",
                                                       "Elementary.exp result.0.0) result.0.3"))),
        "SharedWeight": (None, generate(shared)),
        "IndependentWeight": ("contracts", changed(converse, "from DockRoundoff.PairNative use",
                                                  "from BindingChecks.SharedWeight use")),
        "ReversePremises": ("contracts", changed(converse, "R.Contract d w result.0.6 result.0.7",
                                               "R.Contract d w result.0.7 result.0.6")),
        "WiderDomain": ("pair_base_error", changed(endpoint, "Q.abs (val d) ≤ᵣ nat 6",
                                                   "Q.abs (val d) ≤ᵣ nat 7")),
        "DropEnergyError": ("pair_base_error", changed(endpoint, "rat (bit 39) + rat (bit 41)",
                                                     "rat (bit 39)")),
        "DropSlopeError": ("pair_base_error", changed(endpoint, "rat (bit 35) + rat (bit 39)",
                                                    "rat (bit 35)")),
    }


def check_mutant(name, target, module):
    counts = module["counts"]
    if (not module["elaborated_this_run"] or
            any(counts[k] for k in ("undetermined", "with_holes", "admitted_by_signature",
                                    "axioms", "errors_outside"))):
        raise ValueError(f"incomplete verification of {name}")
    reports = module["declaration_reports"]
    if target is None:
        # Directory reports list failed declarations only.
        if (module["verdict"] != "accepted" or not module["kernel_checked"]
                or counts["admitted"] != 3 or counts["rejected"] or reports):
            raise ValueError(f"{name} must demonstrate an internally consistent wrong weight")
        return "admitted"
    failures = [d for d in reports if d["status"] == "rejected"]
    if (module["verdict"] != "rejected:user" or counts["rejected"] != 1
            or len(failures) != 1 or failures[0]["name"] != target or failures[0]["depends_on_unadmitted"]
            or not failures[0]["errors"] or failures[0]["errors"][0]["kind"] != "TypeMismatch"):
        raise ValueError(f"{name} must directly reject {target} by type mismatch")
    return "rejected"


def report(checker, directory, entry, output, *, negative=False):
    options = ["--declared", "-j", "1"] if negative else []
    result = subprocess.run([checker, "report", "--no-cache", *options, entry],
                            cwd=directory, text=True, capture_output=True, timeout=600)
    output.write_text(result.stdout)
    if result.returncode != int(negative):
        raise RuntimeError(f"unexpected status {result.returncode} for {output}: {result.stderr}")
    info = json.loads(result.stdout)
    if info["caught"] or info["verdict"] != ("rejected:user" if negative else "accepted"):
        raise ValueError(f"unexpected checker verdict in {output}")
    trust = info["trust"]
    trust_key = "on_trust_by_module" if negative else "on_trust"
    if (trust["assumed"] or trust[trust_key] or trust["native_extensions"] != ["nat"]
            or trust.get("on_trust_elsewhere") or trust.get("cached_with_natives")):
        raise ValueError(f"unexpected trust in {output}")
    return info


def audit(checker, out):
    if generate(SOURCE.read_text()) != MODULE.read_text():
        raise ValueError("PairNative.antt is out of sync with pair_base")
    out.mkdir(parents=True, exist_ok=False)
    good = report(checker, PROJECT.parent, "src/PairBinding.antt", out / "positive.json")
    if (any(good["holes"].values())
            or not all(m["elaborated_this_run"] and m["kernel_checked"] for m in good["modules"])
            or not all(d["status"] == "admitted" and d["kernel_checked"] for d in good["declarations"])
            or not {"contracts", "pair_base_error"} <= {d["name"] for d in good["declarations"]}):
        raise ValueError("incomplete pair verification")
    cases = variants()
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".binding-") as work:
        folder = Path(work)
        project = json.loads(PROJECT.read_text())
        project["name"] = "BindingChecks"
        project["mounts"]["DockRoundoff"] = "../roundoff"
        (folder / PROJECT.name).write_text(json.dumps(project))
        src = folder / "src"
        src.mkdir()
        (src / "Lib.antt").write_text("".join(f"pub mod {name}\n" for name in cases))
        for name, (_, text) in cases.items():
            (src / f"{name}.antt").write_text(text)
        bad = report(checker, folder, "src", out / "negative.json", negative=True)
    modules = {m["name"]: m for m in bad["modules"] if m["name"].startswith("BindingChecks.")}
    if (set(modules) != {f"BindingChecks.{name}" for name in cases}
            or not all(m["kernel_checked"] and m["elaborated_this_run"]
                       for m in bad["modules"] if m["name"] not in modules)):
        raise ValueError("unexpected modules or dependency failures in the binding checks")
    checks = {name: check_mutant(name, target, modules[f"BindingChecks.{name}"])
              for name, (target, _) in cases.items()}
    return {
        "sources": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (SOURCE, MODULE, THEOREM, PROJECT)},
        "verdict": good["verdict"], "imports": len(good["modules"]), "cases": checks,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory for both kernel reports")
    args = parser.parse_args()
    checker = Path(os.environ.get("ANTT", ROOT.parent / "toolchain/rattle/build/cargo/release/antt"))
    print(json.dumps(audit(checker.resolve(), args.out), indent=2))
