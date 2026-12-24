"""Synthetic build and two writer invocations. The inert dock file never runs."""
from hashlib import sha256
import json
import shutil
import subprocess
import sys

import pytest

from scripts import example_replay, native_pair, preview_build_input, preview_first_check, stage
from tests.test_example_input import case
from tests.test_example_replay import setup
from tests.test_native_actions import build, collect
from tests.test_preview_first_check import REV, ROOT, pin, put, trees


def record(path, data):
    path.write_bytes(preview_first_check.encode(data))
    return stage.sha(path)


@pytest.fixture
def attempt(case, trees, build, monkeypatch, tmp_path):
    root, tc = trees
    args = setup(case)
    # The launcher writes two synthetic outputs. All other host files
    # come from the source fixture, including its pinned dependencies.
    shutil.copy(args["package"]/"bin/ud2", root/"bin/ud2")
    # A checkout carries the rights files that every staged package includes.
    for name in stage.RIGHTS:
        shutil.copy(ROOT/name, root/name)
    pin(root, False, monkeypatch)
    before = preview_first_check.check(root, REV)
    for name in ("stage4/rattle", "stage5/rattle", "rattle"):
        put(tc/"rattle/build"/name, "fixed compiler")
    ready = preview_first_check.check(root, REV, sha256(preview_first_check.encode(before)).hexdigest())
    evidence = tmp_path/"ready.json"
    ready_sha = record(evidence, ready)
    _, execroot, out, compiler, actions = build
    assert compiler == ready["compiler"]
    for name in ("dock", "dock.verdict"):
        shutil.copy(args["package"]/"libexec/dock", execroot/"bazel-out/k8-fastbuild/bin/dock"/name)
    actions[-1]["actualOutputs"][0]["digest"]["hash"] = args["dock_sha256"]
    hashes = collect(build, release=True)
    record(out/"hashes.json", hashes)
    job = dict(source=REV, source_sha256=ready["project"]["sha256"], compiler=compiler,
               toolchain=ready["toolchain"]["revision"], toolchain_sha256=ready["toolchain"]["sha256"],
               diagnostic_stage2=False, command=["bazel", *preview_build_input.TARGETS["release-programs"]])
    job_sha = record(out/"job.json", job)
    native = dict(artifacts=hashes, log=stage.sha(out/"actions.json"),
                  exit_codes=dict.fromkeys(native_pair.MUTANTS, 1),
                  mutations=dict.fromkeys(native_pair.MUTANTS, "e"*64))
    native_sha = record(out/"native.json", native)
    args["package"] = tmp_path/"delivered"
    stage.stage_verified(args["package"], out/"dock", args["dock_sha256"])
    args["manifest_sha256"] = stage.sha(args["package"]/"manifest.json")
    return dict(ready=evidence, native=out, ready_sha256=ready_sha,
                job_sha256=job_sha, native_sha256=native_sha), args


def verify(attempt, monkeypatch):
    options, args = attempt
    receipt = example_replay.replay(**args)
    monkeypatch.setattr(example_replay, "launch", lambda *a: pytest.fail("launched a package"))
    assert example_replay.replay(**args, receipt_sha256=receipt) == receipt
    from scripts import first_runtime

    inputs = {k: args[k] for k in ("package", "ligand", "receptor", "dest", "center")}
    return first_runtime.verify(**options, **inputs, receipt_sha256=receipt)


def test_matching_handoff(attempt, monkeypatch):
    result = verify(attempt, monkeypatch)
    assert result["qualified"] is False and result["revision"] == REV
    assert result["manifest_sha256"] == attempt[1]["manifest_sha256"]
    assert result["dock_sha256"] == attempt[1]["dock_sha256"]


def test_separately_valid_example_same_dock_and_launcher_but_different_host(attempt, monkeypatch):
    _, args = attempt
    package = args["package"]
    file = package/"ud2/config.py"
    file.write_bytes(file.read_bytes() + b"\n# other runtime\n")
    path = package/"manifest.json"
    meta = json.loads(path.read_bytes())
    meta["sha256"]["ud2/config.py"] = stage.sha(file)
    args["manifest_sha256"] = record(path, meta)
    with pytest.raises(ValueError, match="receipt scope"):
        verify(attempt, monkeypatch)


@pytest.mark.parametrize("field,bad", [
    ("source", "a"*40), ("source_sha256", "a"*64), ("toolchain", "b"*40),
    ("toolchain_sha256", "b"*64), ("compiler", "c"*64), ("diagnostic_stage2", 0),
    ("command", ["bazel", "//dock:dock"]),
])
def test_foreign_job_even_with_updated_pin(attempt, monkeypatch, field, bad):
    options, _ = attempt
    job = options["native"]/"job.json"
    options["job_sha256"] = record(job, {**json.loads(job.read_bytes()), field: bad})
    with pytest.raises(ValueError, match="job"):
        verify(attempt, monkeypatch)


@pytest.mark.parametrize("name", ["ready_sha256", "job_sha256", "native_sha256",
                                  "dock", "dock.verdict", "actions.json", "hashes.json"])
def test_changed_build_record(attempt, monkeypatch, name):
    options, _ = attempt
    if name in options:
        options[name] = "0"*64
    else:
        (options["native"]/name).write_bytes(b"{}")
    with pytest.raises(ValueError):
        verify(attempt, monkeypatch)


def test_resealed_verdict_conflicts_with_dock_action(attempt, monkeypatch):
    options, _ = attempt
    out = options["native"]
    log = out/"actions.json"
    log.write_bytes(log.read_bytes().replace(stage.sha(out/"dock").encode(), b"0"*64))
    report = out/"native.json"
    options["native_sha256"] = record(report, {**json.loads(report.read_bytes()), "log": stage.sha(log)})
    with pytest.raises(ValueError, match="verdict"):
        verify(attempt, monkeypatch)


def test_null_compiler_cannot_let_action_choose_its_own_tool(attempt, monkeypatch):
    options, _ = attempt
    for path, field in ((options["ready"], "ready_sha256"), (options["native"]/"job.json", "job_sha256")):
        options[field] = record(path, {**json.loads(path.read_bytes()), "compiler": None})
    with pytest.raises(ValueError, match="compiler"):
        verify(attempt, monkeypatch)


def test_no_saved_digest_cannot_start_search(attempt, monkeypatch):
    from scripts import first_runtime

    options, args = attempt
    monkeypatch.setattr(example_replay, "launch", lambda *a: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError, match="receipt"):
        first_runtime.verify(**options, **{k: v for k, v in args.items() if not k.endswith("_sha256")},
                             receipt_sha256=None)
    assert not args["dest"].exists()


def test_cli_with_quiescent_export(attempt, trees, monkeypatch):
    options, args = attempt
    receipt = example_replay.replay(**args)
    root, _ = trees
    for folder in ("bench", "scripts"):
        (root/folder).mkdir(exist_ok=True)
        for file in (ROOT/folder).glob("*.py"):
            shutil.copyfile(file, root/folder/file.name)
    pin(root, False, monkeypatch)
    # The standalone reader is part of this synthetic source inventory.
    report = json.loads(options["ready"].read_bytes())
    report["project"] = preview_first_check.native_identity.identity(root, toolchain=False)
    before = {k: v for k, v in report.items() if k not in ("before_sha256", "compiler")}
    report["before_sha256"] = sha256(preview_first_check.encode(dict(before, phase="before"))).hexdigest()
    options["ready_sha256"] = record(options["ready"], report)
    job = options["native"]/"job.json"
    updated = {**json.loads(job.read_bytes()), "source_sha256": report["project"]["sha256"]}
    options["job_sha256"] = record(job, updated)
    cmd = [sys.executable, "-IB", root/"scripts/first_runtime.py", options["ready"], options["native"],
           args["package"], args["ligand"], args["receptor"], args["dest"], "--center", "0", "0", "0",
           "--ready-sha256", options["ready_sha256"], "--job-sha256", options["job_sha256"],
           "--native-sha256", options["native_sha256"], "--receipt-sha256", receipt]
    assert json.loads(subprocess.check_output(cmd))["receipt_sha256"] == receipt
    failed = subprocess.run([*cmd[:-1], "0"*64], capture_output=True)
    assert failed.returncode == 2 and not failed.stdout and b"wrong receipt digest" in failed.stderr
