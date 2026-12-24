"""Two synthetic search processes exercise the real recorder and paired readers."""
from hashlib import sha256
import json
import os
import subprocess

import pytest

from scripts import firstcold_real as controller
from scripts import community_astex as case, example_replay as runtime
from tests.test_community_astex import source
from tests.test_preview_real_reader import response
from tests.test_preview_user import pair, poses


REQUEST = (b"DOCK3 1 1234567 64 20 9 5 1 0 1.0 5.0 10 10 0 0.0 0.3 no 30.0 3.0 1.0 0 0 0 0 0\n"
           b"RD3 -12.5 -11.5 -13.5 12.5 13.5 11.5 1\nfixture\n")


@pytest.fixture
def trial(tmp_path, source, monkeypatch):
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {4}, raising=False)
    monkeypatch.setattr(controller, "HISTORICAL_REQUEST", sha256(REQUEST).hexdigest())

    def setup(request=REQUEST, reply=None, before="", after=""):
        package = tmp_path/"runtime"
        files = dict.fromkeys(runtime.RUNTIME, b"# fixture\n")
        files[runtime.LAUNCHER] = (runtime.stage.ROOT/"bin/ud2").read_bytes()
        files[runtime.DOCK] = f"""#!/usr/bin/env python3
import sys
assert sys.stdin.buffer.read() == {request!r}
sys.stdout.buffer.write({response() if reply is None else reply!r})
""".encode()
        files["ud2/cli.py"] = f"""
import os, sys, subprocess
from pathlib import Path
def main(args=None, *, binary=None):
    if binary is None:
        assert args is None and not any(k.startswith('PANEL_') for k in os.environ)
        args = sys.argv[1:]
        binary = Path(__file__).resolve().parents[1]/'libexec/dock'
    else:
        assert binary.parent == Path.cwd().parent and os.environ['PANEL_MODE']=='plain'
    assert args == ['input.yaml'] and sys.flags.isolated and sys.flags.dont_write_bytecode
    assert not Path('out').exists() and Path('data/ligand.dms').exists()
    assert os.environ['OMP_NUM_THREADS']=='1'
    assert os.environ['CUDA_VISIBLE_DEVICES']=='' and 'PYTHONPATH' not in os.environ
    reply=subprocess.check_output([binary],input={request!r})
    assert reply
    {before}
    Path('out').mkdir()
    Path({runtime.OUTPUT!r}).write_bytes({poses()!r})
    {after}
    Path('ud.log').write_bytes({runtime.STATUS!r})
    sys.stdout.buffer.write({runtime.STATUS!r})
    return 0
""".encode()
        for key, raw in files.items():
            p = package/key
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
            p.chmod(0o700 if key in (runtime.LAUNCHER, runtime.DOCK) else 0o600)
        hashes = {k: sha256(v).hexdigest() for k, v in files.items()}
        raw = json.dumps(dict(build="rattle", sha256=hashes)).encode()
        (package/"manifest.json").write_bytes(raw)

        def script_instead_of_elf(data):
            assert data == files[runtime.DOCK]

        monkeypatch.setattr(runtime, "_executable_segments", script_instead_of_elf)
        return dict(package=package, inputs=source, dest=tmp_path/"attempt", record_streams=True,
                    manifest_sha256=sha256(raw).hexdigest(),
                    launcher_sha256=hashes[runtime.LAUNCHER], dock_sha256=hashes[runtime.DOCK])
    return setup


def test_default_launcher_and_distinct_receipts(trial, monkeypatch):
    args = trial()
    args.pop("record_streams")
    primary = args["dest"]
    monkeypatch.setenv("PANEL_MODE", "sampled")
    monkeypatch.setenv("PANEL_BINARY", "/unavailable")
    token = controller.run(**args)
    entry = json.loads((primary/"receipt.json").read_bytes())
    assert entry["schema"] == "firstcold-launch-v2"
    assert "dock_usage" not in entry and entry["historical"] == {"sdf_equal": False}
    assert entry["output"]["schema"] == "preview-user-v1"
    assert entry["output"]["count"] == 2
    assert not any(key in entry["output"] for key in ("request_sha256", "response_sha256"))
    assert not (primary/"profile_process").exists()
    for call in entry["calls"]:
        assert call["command"][1:] == ["-IB", str(args["package"]/runtime.LAUNCHER), "input.yaml"]
        for key in ("request", "response", "usage.log"):
            assert not (primary/call["folder"]/key).exists()
    other = dict(args, dest=primary.parent/"recorded", record_streams=True)
    other_pin = controller.run(**other)
    recorded = json.loads((other["dest"]/"receipt.json").read_bytes())
    assert other_pin != token and recorded["schema"] == "firstcold-real-v2"
    for key in ("count", "sdf_sha256", "poses"):
        assert entry["output"][key] == recorded["output"][key]
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("unexpected launch"))
    assert controller.run(**args, receipt_sha256=token) == token
    with pytest.raises(ValueError):
        controller.run(**args, record_streams=True, receipt_sha256=token)
    with pytest.raises(ValueError):
        controller.run(**dict(other, record_streams=False), receipt_sha256=other_pin)


@pytest.mark.parametrize("after", [
    "Path('request').write_bytes(b'unexpected')",
    f"if Path.cwd().name=='two': Path({runtime.OUTPUT!r}).write_bytes({poses(1)!r})",
    f"Path({runtime.OUTPUT!r}).write_bytes({poses(title='foreign')!r})",
])
def test_plain_launcher_rejects_unexpected_stream_or_invalid_sdf(trial, after):
    args = trial(after=after)
    args.pop("record_streams")
    with pytest.raises(ValueError):
        controller.run(**args)
    assert (args["dest"]/"failure.json").exists()
    assert not (args["dest"]/"receipt.json").exists()


def test_readback_keeps_difference_and_verifies_without_launch(trial, monkeypatch):
    args = trial()
    monkeypatch.setenv("PYTHONPATH", "/absent")
    token = controller.run(**args)
    root = args["dest"]
    report = json.loads((root/"receipt.json").read_bytes())
    assert report["output"]["count"] == 2 and report["output"]["seed"] == 1234567
    assert report["output"]["poses"][0]["pose_score"] == -2
    assert report["historical"] == {"request_equal": True, "sdf_equal": False}
    assert [c["returncode"] for c in report["calls"]] == [0, 0]
    assert report["inputs"] == case.INPUTS and report["qualified"] is False
    assert (root/"one/request").read_bytes() == (root/"two/request").read_bytes() == REQUEST
    assert (root/"two/response").read_bytes() == response()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("unexpected launch"))
    assert controller.run(**args, receipt_sha256=token) == token
    with pytest.raises(FileExistsError):
        controller.run(**args)
    (root/"two/response").write_bytes(b"stale")
    with pytest.raises(ValueError):
        controller.run(**args, receipt_sha256=token)


@pytest.mark.parametrize("fault", ["manifest", "launcher", "dock", "input", "affinity", "stale"])
def test_refuse_before_search(trial, monkeypatch, fault):
    args = trial()
    if fault == "input":
        (args["inputs"]/"grid.json").write_bytes(b"{}")
    elif fault == "affinity":
        monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {4, 5})
    elif fault == "stale":
        args["dest"].mkdir()
        with pytest.raises(FileExistsError):
            controller.run(**args)
        assert not list(args["dest"].iterdir())
        return
    else:
        args[fault+"_sha256"] = "0"*64
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError):
        controller.run(**args)
    assert json.loads((args["dest"]/"failure.json").read_bytes())["calls"] == []


@pytest.mark.parametrize("fault", ["exit", "header", "reply"])
def test_preserve_failed_process_and_inconsistent_pairs(trial, fault):
    if fault == "exit":
        args = trial(before="return 23")
    elif fault == "header":
        args = trial(request=REQUEST.replace(b"64 20", b"64 10"))
    else:
        args = trial(reply=response().replace(b"-2 -3", b"-1 -3"))
    with pytest.raises(ValueError):
        controller.run(**args)
    root = args["dest"]
    records = json.loads((root/"failure.json").read_bytes())["calls"]
    assert (root/"one/request").is_file() and not (root/"receipt.json").exists()
    assert [c["returncode"] for c in records] == ([23] if fault == "exit" else [0, 0])
    assert (root/"two").exists() == (fault != "exit")


def test_timeout_keeps_attempt_and_stops(trial, monkeypatch):
    args = trial(before="import time; time.sleep(5)")
    monkeypatch.setattr(controller, "TIMEOUT", 0.15)
    with pytest.raises(subprocess.TimeoutExpired):
        controller.run(**args)
    root = args["dest"]
    call, = json.loads((root/"failure.json").read_bytes())["calls"]
    assert call["timeout"] is True and call["returncode"] != 0
    assert not (root/"two").exists()


def test_rehashed_claims_do_not_override_reader(trial):
    args = trial()
    controller.run(**args)
    path = args["dest"]/"receipt.json"
    report = json.loads(path.read_bytes())
    report["historical"]["sdf_equal"] = True
    raw = controller.encode(report)
    path.write_bytes(raw)
    with pytest.raises(ValueError, match="inconsistent receipt"):
        controller.run(**args, receipt_sha256=sha256(raw).hexdigest())


@pytest.mark.parametrize("recorded, name, original", [
    (False, runtime.OUTPUT, poses(1)),
    (True, runtime.OUTPUT, poses(1)),
    (True, "request", REQUEST.replace(b"fixture", b"different")),
    (True, "response", response().replace(b"0 0 1\n", b"0 0 1.000\n", 1)),
], ids=["standard-sdf", "recorded-sdf", "request", "response"])
def test_second_launch_cannot_rewrite_first(trial, recorded, name, original):
    args = trial(before="if Path.cwd().name == 'two': assert Path('../one.json').is_file()",
                 after=f"Path('../one/{name}').write_bytes({original!r} "
                       f"if Path.cwd().name == 'one' else Path({name!r}).read_bytes())")
    args["record_streams"] = recorded
    with pytest.raises(ValueError, match="changed since launch"):
        controller.run(**args)
    dest = args["dest"]
    assert (dest/"one"/name).read_bytes() == (dest/"two"/name).read_bytes() != original
    first, second = json.loads((dest/"failure.json").read_bytes())["calls"]
    assert json.loads((dest/"one.json").read_bytes()) == first
    assert json.loads((dest/"two.json").read_bytes()) == second
    assert first["files"][name] == sha256(original).hexdigest() != second["files"][name]
    assert not (dest/"receipt.json").exists()


@pytest.mark.parametrize("recorded", [False, True])
def test_offline_rejects_rehashed_false_launch_digest(trial, monkeypatch, recorded):
    args = trial()
    args["record_streams"] = recorded
    controller.run(**args)
    dest = args["dest"]
    report = json.loads((dest/"receipt.json").read_bytes())
    first = report["calls"][0]
    first["files"]["response" if recorded else runtime.OUTPUT] = "0"*64
    (dest/"one.json").write_bytes(controller.encode(first))
    report["files"]["one.json"] = sha256(controller.encode(first)).hexdigest()
    raw = controller.encode(report)
    (dest/"receipt.json").write_bytes(raw)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError, match="changed since launch"):
        controller.run(**args, receipt_sha256=sha256(raw).hexdigest())
