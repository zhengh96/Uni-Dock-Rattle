"""Isolated per-file no-cache check and direct rejection controls for RowReuse."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from scripts.proof_audit import CHECKER, ROOT, SEMANTIC_KINDS


MODULE = "DockRoundoff.RowReuse"
CONTROLS = (
    ("strict_witness", "|| below (accumulate p up) q", "|| F.le (accumulate p up) q"),
    ("lower_witness", "outside p q = below q (accumulate p down)",
     "outside p q = F.le q (accumulate p down)"),
    ("matched", "(outside a u || outside b v) || outside c w",
     "(outside a u || outside b w) || outside c w"),
)


def verify(report, status, target):
    trust = report["trust"]
    if (report["module"] != MODULE or report["caught"] or report["stopped"] or
            report["reused_declarations"] or not report["elaborated_this_run"] or
            any(report["holes"].values()) or trust["assumed"] or trust["on_trust"] or
            trust["on_trust_elsewhere"] or trust["cached_with_natives"] or
            trust["native_extensions"] != ["nat"]):
        raise ValueError("unexpected trust or incomplete check")
    if not report["modules"] or any(
            not m["kernel_checked"] or not m["elaborated_this_run"] or m["reused_declarations"]
            for m in report["modules"]):
        raise ValueError("unchecked dependency")
    ds = report["declarations"]
    if not target:
        if (status or report["verdict"] != "accepted" or
                not {"guard", "retained", "fast", "slow", "planes", "strict_boundary",
                     "fast_witness", *(name for name, _, _ in CONTROLS)} <= {d["name"] for d in ds}
                or any(not d["kernel_checked"] or d["status"] != "admitted" for d in ds)):
            raise ValueError("missing positive verdict")
        return f"{len(ds)} admitted, {len(report['modules'])} imports"
    failed = [d for d in ds if d["name"] == target and d["status"] == "rejected"
              and not d["depends_on_unadmitted"] and d["errors"]]
    if (status != 1 or report["verdict"] != "rejected:user" or len(failed) != 1 or
            failed[0]["errors"][0]["kind"] not in SEMANTIC_KINDS):
        raise ValueError(f"missing direct refusal of {target}")
    return failed[0]["errors"][0]["kind"]


def check(out):
    out = out.resolve()
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".row-reuse-") as temp:
        folder = Path(temp)
        shutil.copy(ROOT / "roundoff/antt-project.json", folder)
        src = folder / "src"
        shutil.copytree(ROOT / "roundoff/src", src)
        parent = src / "Lib.antt"
        if parent.read_text().splitlines().count("pub mod RowReuse") != 1:
            raise ValueError("missing or duplicate RowReuse registration")
        path = src / "RowReuse.antt"
        text = path.read_text()
        for name, old, new in [("", "", ""), *CONTROLS]:
            if old and text.count(old) != 1:
                raise ValueError(f"ambiguous mutation for {name}")
            path.write_text(text.replace(old, new) if old else text)
            tag = name or "accepted"
            with (out / f"{tag}.json").open("xb") as stdout, (out / f"{tag}.err").open("xb") as stderr:
                status = subprocess.run(
                    [CHECKER, "report", "--no-cache", "--allow-native-ext", "nat", "src/RowReuse.antt"],
                    cwd=folder, stdout=stdout, stderr=stderr, timeout=180).returncode
            (out / f"{tag}.exit").write_text(f"{status}\n")
            result = verify(json.loads((out / f"{tag}.json").read_text()), status, name)
            print(tag, hashlib.sha256(path.read_bytes()).hexdigest(), result, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    check(parser.parse_args().out)
