"""Run one isolated upstream PROTAC test. Retain the original pytest exit code."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from xml.etree import ElementTree

from bench.protac_control_build import CLI, REVISION, digest

NODE = "tests/test_protac_docking.py::TestPostProcessing::test_postprocess_full"
PLAN = "3fc2a7c16005c40efe3c688a69dd7ba86b9b4eb00c58e1c0646f3e7fb196b12f"
EXPORTS = {"docked_protac_all.sdf", "docked_vhl_all.pdb", "docked_complex_all.pdb"}


def loaded(text, path, pid):
    events = re.findall(r"^\s*(\d+):\s*calling init: (.+?/pipeline[^/\n]*\.so)\s*$", text, re.M)
    if events != [(str(pid), str(path))]:
        raise ValueError("unexpected child extension")


def classify(rows, xml, code):
    if [x["event"] for x in rows] != ["child", "docking", "postprocess"]:
        raise ValueError("missing or out-of-order evidence")
    child, docking, post = rows
    if (child["code"] != 0 or docking["ligand"] != 900 or docking["receptor"] != 1744
            or not docking["sdf"] or post["sdf"] != docking["sdf"] or post["dump_all"] is not False
            or not post["atoms"] or post["coords"] != [393]*len(post["atoms"])
            or post["atoms"] != [131]*len(post["atoms"])):
        raise ValueError("invalid docking or in-memory reconstruction")
    tree = ElementTree.fromstring(xml)
    suite, = tree.findall("testsuite")
    case, = suite.findall("testcase")
    if (any(suite.get(k) != v for k, v in {"tests":"1", "errors":"0", "skipped":"0"}.items())
            or case.get("classname") != "tests.test_protac_docking.TestPostProcessing"
            or case.get("name") != "test_postprocess_full" or case.findall("error") or case.findall("skipped")):
        raise ValueError("not a completed single upstream test")
    files = set(post["files"])
    if (code == 0 and suite.get("failures") == "0" and not case.findall("failure")
            and EXPORTS <= files):
        return "pass"
    if (code == 1 and suite.get("failures") == "1" and files == {"receptor_brd4.pdb"}):
        failure, = case.findall("failure")
        text = failure.text or ""
        if ("tests/test_protac_docking.py:355: AssertionError" in text
                and "assert os.path.isfile(protac_sdf)" in text):
            return "missing-export"
    raise ValueError("unresolved or different assertion")


def verify(source, manifest):
    if manifest["source"] != REVISION or manifest["cli"] != CLI or len(manifest["objects"]) != 53:
        raise ValueError("unexpected reference identity")
    for name, expected in {**manifest["inputs"], manifest["extension"]:manifest["binary"]}.items():
        path = source/name
        if path.is_symlink() or digest(path) != expected:
            raise ValueError(f"changed reference file {name}")


def run(build, dest, plan):
    if digest(plan) != PLAN:
        raise ValueError("unexpected plan")
    source = build/"source"
    manifest = json.loads((build/"build.json").read_text())
    verify(source, manifest)
    dest.mkdir()
    plugin = dest/"plugin"
    plugin.mkdir()
    hook = Path(__file__).with_name("protac_control_hook.py")
    shutil.copyfile(hook, plugin/hook.name)
    cmd = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-p", "protac_control_hook",
           "-o", "addopts=", "-v", "--tb=long", f"--basetemp={dest/'temp'}",
           f"--junitxml={dest/'control.xml'}", NODE]
    env = dict(os.environ, PROTAC_CONTROL=str(dest), PYTHONPATH=f"{plugin}:{source/'unidock'}",
               LD_DEBUG="files", LD_DEBUG_OUTPUT=str(dest/"loader"), PYTHONDONTWRITEBYTECODE="1",
               PYTHONNOUSERSITE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", CUDA_VISIBLE_DEVICES="",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_MAX_THREADS="1")
    env.pop("PYTEST_ADDOPTS", None)
    launch = dict(started=datetime.now(timezone.utc).isoformat(), command=cmd, plan=PLAN,
                  build=digest(build/"build.json"), hook=digest(hook), runner=digest(Path(__file__)),
                  interpreter=digest(Path(sys.executable)), cpu=sorted(os.sched_getaffinity(0)))
    (dest/"launch.json").write_text(json.dumps(launch)+"\n")
    with (dest/"pytest.log").open("w") as log:
        result = subprocess.run(cmd, cwd=source, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240)
    (dest/"exit").write_text(str(result.returncode)+"\n")
    verify(source, manifest)
    rows = [json.loads(line) for line in (dest/"events.jsonl").read_text().splitlines()]
    verdict = classify(rows, (dest/"control.xml").read_text(), result.returncode)
    child, docking, post = rows
    loader = dest/f"loader.{child['pid']}"
    module = source/manifest["extension"]
    loaded(loader.read_text(), module, child["pid"])
    if (Path(docking["processing"]) != source/"unidock/unidock_processing/__init__.py"
            or Path(post["pipeline"]) != module or post["version"] != "0.4.8"):
        raise ValueError("unexpected Python modules")
    files = ["child.py", "child.stdout", "child.stderr", "control.xml", "events.jsonl",
             "pytest.log", "launch.json", "engine.sdf", "ligand.dms", "receptor.dms", loader.name, "exit"]
    report = dict(verdict=verdict, exit=result.returncode, binary=manifest["binary"],
                  outputs={name:digest(dest/name) for name in files}, poses=len(post["atoms"]),
                  files=post["files"], finished=datetime.now(timezone.utc).isoformat())
    (dest/"result.json").write_text(json.dumps(report, sort_keys=True)+"\n")
    print(verdict, result.returncode, report["poses"], digest(dest/"result.json"))
    return result.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("build", "dest", "plan"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.build.resolve(), args.dest.resolve(), args.plan))
