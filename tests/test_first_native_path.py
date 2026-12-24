"""Exercise the documented Bash handoff on synthetic files without running an engine."""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


def snippet(guide, marker):
    blocks = re.findall(r"^```bash\n(.*?)^```$", (ROOT/guide).read_text(), re.M | re.S)
    block, = [text for text in blocks if marker in text]
    return block


def shell(project, body, **variables):
    tools = project.parent/"tools"
    tools.mkdir(exist_ok=True)
    for name in ("sha256sum", "realpath", "cut", "mktemp", "cp", "awk"):
        if not (tools/name).exists():
            (tools/name).symlink_to(shutil.which(name))
    return subprocess.run(["bash", "-euc", body], executable=shutil.which("bash"),
                          env=dict(PATH=str(tools), project=str(project), **variables),
                          cwd=project, text=True, capture_output=True, timeout=10)


@pytest.mark.parametrize("layout", ["exact", "old-log", "missing", "two", "link", "wrong-log"])
def test_single_native_directory(tmp_path, layout):
    project = tmp_path/"source tree"
    native = project/"build/native-record"
    native.mkdir(parents=True)
    (project/"bin").mkdir()
    (project/"bin/ud2").write_bytes(b"launcher")
    for name in ("job.json", "native.json", "dock.verdict"):
        (native/name).write_bytes(name.encode())
    log = project/"build/native-release.log" if layout == "old-log" else tmp_path/"release.log"
    log.write_text(str(native if layout != "wrong-log" else native.parent/"native-other") + "\n")
    if layout == "missing":
        native.rename(tmp_path/"missing")
    if layout == "two":
        (project/"build/native-second").mkdir()
    if layout == "link":
        native.symlink_to(native.rename(tmp_path/"linked"), target_is_directory=True)
    body = snippet("docs/first-runtime.md", "native_dirs=(")
    result = shell(project, body + '\nprintf "%s\\n" "$native"\n', release_log=str(log))
    if layout in ("exact", "old-log"):
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines()[-1] == str(native)
    else:
        assert result.returncode != 0


def test_documented_postbuild_handoff(tmp_path):
    project, log = tmp_path/"source tree", tmp_path/"private records"
    package, native = project/"build/release", project/"build/native-a"
    for folder in (log, package, native, project/"bin"):
        folder.mkdir(parents=True)
    for file in (project/"bin/ud2", native/"dock.verdict", native/"job.json", native/"native.json",
                 log/"ready.json", package/"manifest.json"):
        file.write_text(file.name)
    digest = lambda text: sha256(text.encode()).hexdigest()
    manifest = digest("manifest.json")
    (log/"release.log").write_text(f"{native}\n{manifest} {package}/manifest.json\n")
    trace = tmp_path/"commands"
    # Only post-command snippets. The example controller and final reader
    # record argv instead of executing either Python program.
    preflight, runtime = "docs/preview-first-check.md", "docs/first-runtime.md"
    body = "\n".join((
        """python3.12() { printf '%s\\n' "$@" >>"$trace"; printf '%s\\n' "$saved"; }""",
        snippet(preflight, "READY_JSON="),
        snippet(preflight, "manifest_sha="),
        snippet(runtime, "native_dirs=("),
        snippet(runtime, "MANIFEST_SHA256=$manifest_sha"),
        snippet("docs/example-replay.md", "args=("),
        'RECEIPT_SHA256="$pin"',
        snippet(runtime, "scripts/first_runtime.py"),
    ))
    assert "native_pair" not in body and "scripts/bootstrap.sh" not in body
    result = shell(project, body, log=str(log), release_log=str(log/"release.log"),
                   LIGAND="/own/a ligand.sdf", RECEPTOR="/own/b.pdb",
                   CX="1", CY="-2", CZ="3", saved="a"*64, trace=str(trace))
    assert result.returncode == 0, result.stderr
    work, = log.glob("runtime.*")
    assert (work/"engine/manifest.json").read_bytes() == b"manifest.json"
    paths = [str(work/"engine"), "/own/a ligand.sdf", "/own/b.pdb", str(work/"search"),
             "--center", "1", "-2", "3"]
    replay = ["-IB", str(project/"scripts/example_replay.py")]
    args = paths + ["--manifest-sha256", manifest, "--launcher-sha256", digest("ud2"),
                    "--dock-sha256", digest("dock.verdict")]
    receipt = ["--receipt-sha256", "a"*64]
    assert trace.read_text().splitlines() == [
        *replay, "run", *args, *replay, "verify", *args, *receipt,
        "-IB", "scripts/first_runtime.py", str(log/"ready.json"), str(native), *paths,
        "--ready-sha256", digest("ready.json"), "--job-sha256", digest("job.json"),
        "--native-sha256", digest("native.json"), *receipt,
    ]
