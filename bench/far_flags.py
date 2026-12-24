"""UDR-FARFLAGS01. Compare static fields only in a private Rust development copy."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import subprocess

from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]
REQUESTS = {
    "1G9V": "31242398d6d6d95c8849455b97bb16b09eee143a2769a58dc6a58c8ce5d50275",
    "1S19": "d17f195111514c8ac375ee22e7913827274f0051acab7282e73e318b23e41cb6",
    "2BSM": "9d536ef2a5b035e20c9cd2797915be65826c5b3ae4acee5a2a129ec93ce4d2d3",
}


def instrument(source):
    if sha256(source).hexdigest() != "8c16e0e9af4a6ac62d3f5e5b78428556253cda237a4a4bc252b48df699e4c6c9":
        raise ValueError("unreviewed Cartesian host")
    original = source.decode()
    # Keep the original method intact for an independent final comparison.
    trial = original[original.index("    pub fn cartesian_observed"):]
    for before, after in (
        ("pub fn cartesian_observed<F, R>(&self,",
         "pub(crate) fn trial<F, R>(&self, audit: &mut crate::Audit,"),
        ("                let (hydro, aromatic, bond) = a.contact_flags(b);",
         "                let (hydro, aromatic, bond) = audit.flags(a, b, gap, w.hydrophobic);"),
        ("                    angle(a,", "                    audit.angles += 1;\n                    angle(a,"),
        ("                observe(false, i, j);",
         """                audit.steps.push([e, angular, sx.2, sy.2, sz.2].map(crate::bits));
                observe(false, i, j);"""),
        ("                        g[k] = update_attachment(g[k], angular, derivative);",
         """                        g[k] = update_attachment(g[k], angular, derivative);
                        audit.attachments.push((k, g[k].map(crate::bits)));"""),
    ):
        if trial.count(before) != 1:
            raise ValueError("ambiguous Cartesian intervention")
        trial = trial.replace(before, after)
    return original + "\nimpl Search<'_> {\n" + trial


def build(folder):
    folder.mkdir()
    src = ROOT / "physics/src"
    for module in ("geometry", "grid", "input", "topology", "torsion", "vina", "cutoff", "score"):
        shutil.copyfile(src / f"{module}.rs", folder / f"{module}.rs")
    (folder / "objective.rs").write_text(instrument((src / "objective.rs").read_bytes()))
    (folder / "kernels.rs").write_text(render(ROOT))
    shutil.copyfile(Path(__file__).with_suffix(".rs"), folder / "trial.rs")
    cmd = ["rustc", "--edition=2024", "-C", "codegen-units=1", "-C", "overflow-checks=yes"]
    if not shutil.which("cc") and platform.machine() == "x86_64" and platform.system() == "Linux":
        cmd += ["--target", "x86_64-unknown-linux-musl", "-C", "linker=rust-lld"]
    subprocess.run([*cmd, "trial.rs", "-o", "trial"], cwd=folder, check=True, timeout=60)
    return folder / "trial"


def panel(root, program):
    rows = {}
    for name, pin in REQUESTS.items():
        raw = (root / name / "plain/request").read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError(f"changed request {name}")
        rd3 = raw.split(b"\n", 1)[1].split(b"\nFF1 ", 1)[0]
        out = subprocess.run([program, "search"], input=rd3, stdout=subprocess.PIPE,
                             check=True, timeout=20)
        rows[name] = json.loads(out.stdout)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path, help="PROFILE4DD4 block 1")
    parser.add_argument("build", type=Path, help="new private directory")
    args = parser.parse_args()
    program = build(args.build)
    subprocess.run([program, "controls"], check=True, timeout=20)
    rows = panel(args.captures, program)
    print(json.dumps(rows, indent=2))
    if not all(2 * r["skipped"] >= r["hits"] > 0 and r["hydro_saved"] > 0 for r in rows.values()):
        raise SystemExit("screen failed")
