"""Synthetic archive, receipts and two-atom search controls for EXPORT02."""
import io
import json
from pathlib import Path
import tarfile

import pytest
import yaml

from scripts import preview_consume02_audit as audit
from scripts import preview_real_reader as reader
from scripts.preview_consumer_4dd4 import encode
from tests.test_preview_real_reader import run_pair
from tests.test_preview_user import pair


def archive(*extra):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as tar:
        for name, kind in (("results", tarfile.DIRTYPE), ("results/test", tarfile.REGTYPE), *extra):
            member = tarfile.TarInfo(name)
            member.type = kind
            member.uid = member.gid = 1001
            member.mode = 0o700 if member.isdir() else 0o600
            tar.addfile(member)
    return stream.getvalue()


def test_archive_identity():
    assert audit.unpack(archive(), {"test"}) == {"test": b""}


@pytest.mark.parametrize("entry", [
    ("results/test", tarfile.REGTYPE), ("results/../test", tarfile.REGTYPE),
    ("results/link", tarfile.SYMTYPE), ("results/x", tarfile.LNKTYPE),
    ("results/x", tarfile.DIRTYPE),
])
def test_reject_ambiguous_destination(entry):
    with pytest.raises(ValueError):
        audit.unpack(archive(entry), {"test"})


def test_hidden_second_archive():
    with pytest.raises(ValueError):
        audit.unpack(archive() + archive(), {"test"})


def test_preflight_requires_all_successes():
    files = {"status": b"0\n", "exit": b"0\n", "pipeline.exit": b"0\n0\n",
             "missing.log": b"", "container.log": b"", "stage.log": b"Sent 941 regular files\n"}
    audit.success(files)
    for name, bad in [("exit", b"1\n"), ("status", b"1\n"), ("missing.log", b"short\n"),
                      ("pipeline.exit", b"0\n"), ("pipeline.exit", b"1\n0\n"),
                      ("pipeline.exit", b"0\n1\n"), ("stage.log", b"Sent 940 regular files\n")]:
        with pytest.raises(ValueError):
            audit.success({**files, name: bad})


def test_attempt_requires_an_independent_pin_and_exact_inventory(tmp_path):
    raw = audit.digest(b"x").encode() + b"  status\n"
    (tmp_path / "attempt.sha256").write_bytes(raw)
    (tmp_path / "status").write_bytes(b"x")
    for token in (audit.digest(raw), "0" * 64):
        with pytest.raises(ValueError):
            audit.attempt(tmp_path, token)


@pytest.mark.parametrize("location,reason", [
    ("attempt/verified.json", "embedded readback"),
    ("attempt/results/readback.json", "embedded readback"),
    ("bundle/readback.json", "embedded readback"),
    ("link", "unexpected link"),
    ("external.json", "unexpected host output"),
])
@pytest.mark.parametrize("relative", [False, True])
def test_readback_location_before_inventory(tmp_path, monkeypatch, location, reason, relative):
    monkeypatch.chdir(tmp_path)
    base = Path(".") if relative else tmp_path
    root, bundle = base/"attempt", base/"bundle"
    (root/"results").mkdir(parents=True)
    bundle.mkdir()
    readback = base/location
    if location == "link":
        (root/"verified.json").write_bytes(b"saved")
        readback.symlink_to("attempt/verified.json")
    else:
        readback.write_bytes(b"saved")
    # A separate file reaches the deliberately incomplete host inventory.
    keys = "attempt transfer readback source config ligand receptor".split()
    with pytest.raises(ValueError, match=reason):
        audit.verify(root, bundle, readback, base, **{k+"_sha256": "0"*64 for k in keys})


@pytest.fixture
def runtime(monkeypatch):
    def listing(names):
        return b"".join(f"{audit.digest(name.encode())}  {name}\n".encode() for name in names)

    staged = listing([f"tool-{i}" for i in range(7)])
    control = staged + f"{audit.digest(staged)}  staged.sha256\n".encode()
    control += listing([f"host-{i}" for i in range(6)])
    monkeypatch.setattr(audit, "MATERIAL", {"staged.sha256": audit.digest(staged)})
    image = "sha256:6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969"
    args = [image, "/bundle", "b"*64, "/readback", "c"*64, "8", audit.digest(control)]
    log = b"SHA256SUMS: OK\n"+b"".join(row[66:]+b": OK\n" for row in control.splitlines())
    outer = {"controller.sha256": control, "invocation": ("\n".join(args)+"\n").encode(), "launch.log": log}
    pins = {"ligand.dms": "a"*64, "receptor.dms": "d"*64}
    transcript = ("uid=1001 gid=1001 groups=1001\nCapEff:\t0000000000000000\nNoNewPrivs:\t1\n"
                  "Cpus_allowed_list:\t8\nPython 3.12.2\nNo broken requirements found.\nuse/consumer.json: OK\n")
    transcript += "".join(f"{v}  data/{k}\n" for k,v in pins.items())
    transcript += "".join(f"{k} {v}\n" for k,v in audit.RUNTIME.items())
    results = {"transcript": transcript.encode(), "exit": b"0\n", "consumer.log": b"", "staged.sha256": staged}
    return outer, results, args[2], args[4], pins


@pytest.mark.parametrize("other", [
    b"uid=1000 gid=1000", b"NoNewPrivs: 0", b"CapEff: 0000000000000010",
    b"Cpus_allowed_list: 6", b"Python 3.12.5", b"NumPy 2.0.0",
    b"e"*64+b"  data/ligand.dms", b"use/consumer.json: FAILED",
])
def test_conflicting_transcripts(runtime, other):
    assert audit.environment(*runtime) == 8
    runtime[1]["transcript"] += other+b"\n"
    with pytest.raises(ValueError):
        audit.environment(*runtime)


def test_controller_checks_must_finish(runtime):
    runtime[0]["launch.log"] = runtime[0]["launch.log"].replace(b"tool-1: OK", b"tool-1: FAILED")
    with pytest.raises(ValueError):
        audit.environment(*runtime)


@pytest.mark.parametrize("path", [b"/bundle", b"/bundle/result", b"/other/../bundle/result"])
def test_original_launch_requires_separate_readback(runtime, path):
    outer = runtime[0]
    outer["invocation"] = outer["invocation"].replace(b"/readback", path)
    with pytest.raises(ValueError):
        audit.environment(*runtime)


@pytest.fixture
def calls():
    files = {}
    pins = {"ligand.dms": "1"*64, "receptor.dms": "2"*64}
    for i, (name, argv) in enumerate(audit.commands("0"*64, pins).items(), 1):
        info = dict(argv=argv, cwd="/work/results/use" + ("" if name == "reader" else "/" + name),
                    affinity=[8], exit=0, timed_out=False, instrument=name.startswith("recorded"),
                    started_ns=i*100000, finished_ns=i*100000+99999, elapsed_ns=99000,
                    timeout_s=120 if name == "reader" else 1950, user_us=60, system_us=30)
        files[name+".json"] = encode(info)
        files[name+".err"] = b""
        if info["instrument"]:
            files[name+"/usage.log"] = b"dock-rusage-us 43 23\n"
    return files, "0"*64, pins, 8, 0, 500000


def test_separate_costs(calls):
    costs, usage = audit.calls(*calls)
    assert costs["first"] == {"user_us": 60, "system_us": 30, "elapsed_ns": 99000}
    assert set(usage) == {"recorded-1", "recorded-2"}
    assert usage["recorded-2"]["user_us"] == 43


@pytest.mark.parametrize("key,bad", [
    ("affinity", [8.0]), ("exit", False), ("exit", 1), ("timed_out", True),
    ("started_ns", 120000), ("finished_ns", 500001), ("timeout_s", 120),
    ("instrument", False), ("argv", ["other"]), ("cwd", "/work/results/use/recorded-1"),
    ("system_us", -1), ("user_us", 4), ("user_us", 1000), ("elapsed_ns", 101000), ("elapsed_ns", True),
])
def test_reject_mismatched_costs_or_commands(calls, key, bad):
    raw = calls[0]
    rec = json.loads(raw["recorded-2.json"])
    rec[key] = bad
    raw["recorded-2.json"] = encode(rec)
    with pytest.raises(ValueError):
        audit.calls(*calls)


def test_multiple_or_duplicate_receipts(calls):
    raw = calls[0]
    raw["reader.json"] = b'{"exit":1,' + raw["reader.json"][1:]
    with pytest.raises(ValueError):
        audit.calls(*calls)


def test_multiple_usage_rows(calls):
    calls[0]["recorded-1/usage.log"] *= 2
    with pytest.raises(ValueError):
        audit.calls(*calls)


def test_ordinary_launch_claims_no_process_cpu(calls):
    rec = json.loads(calls[0]["first.json"])
    rec.update(user_us=0, system_us=0)
    calls[0]["first.json"] = encode(rec)
    with pytest.raises(ValueError):
        audit.calls(*calls)


@pytest.fixture
def observations(run_pair, pair, monkeypatch):
    one, two, pins = run_pair
    report = reader.check(one, two, **pins)
    files = {"reader.out": (json.dumps(report, sort_keys=True) + "\n").encode()}
    for name, root in (("first", one), ("recorded-1", one), ("recorded-2", two)):
        files[name+".out"] = files[name+"/ud.log"] = b"CPU task screen\nout/ligand_1.sdf\n"
        files[name+"/out/ligand_1.sdf"] = (root/"out/my.input_1.sdf").read_bytes()
        files[name+"/input.yaml"] = (root/"input.yaml").read_bytes()
        if name != "first":
            for key in ("request", "response"):
                files[name+"/"+key] = (root/key).read_bytes()
    monkeypatch.setattr(audit, "REQUEST", audit.digest(files["recorded-1/request"]))
    return (files, pins["config_sha256"],
            {"ligand.dms": pins["ligand_sha256"], "receptor.dms": pins["receptor_sha256"]},
            pair[0].read_bytes())


def test_reconstruct_reader(observations):
    assert audit.observed(*observations)["poses"] == 2


def test_remap_only_two_original_filenames(run_pair, pair):
    one, _, _ = run_pair
    data = one / "inputs"
    data.mkdir()
    raw = pair[0].read_bytes()
    pins = {}
    for name in ("ligand.dms", "receptor.dms"):
        (data / name).write_bytes(raw)
        pins[name] = audit.digest(raw)
    original = yaml.safe_load((one / "input.yaml").read_bytes())
    original["Advanced"].update(seed=1234567, num_pose=10)
    original["Inputs"] = {key+"_dms_full": "/before/"+key+".dms" for key in ("ligand", "receptor")}
    original_bytes = yaml.safe_dump(original, sort_keys=False).encode()
    config = original_bytes.replace(b"/before/", b"/work/data/")
    def check(src):
        return audit.inputs({"source.yaml": src, "input.yaml": config}, data, pins,
                            audit.digest(src), audit.digest(config))
    assert check(original_bytes) == raw
    for mutation in (original_bytes.replace(b"/before/ligand.dms", b"/before/receptor.dms"),
                     original_bytes.replace(b"Inputs:\n", b"Inputs:\n  other: input\n")):
        assert mutation != original_bytes
        with pytest.raises(ValueError):
            check(mutation)


@pytest.mark.parametrize("fault", ["first", "log", "request", "both", "count", "reader", "reply", "heavy"])
def test_same_bytes_can_still_be_wrong(observations, fault):
    files = observations[0]
    if fault == "first":
        files["first/out/ligand_1.sdf"] += b"\n"
    elif fault == "log":
        files["recorded-2/ud.log"] = b"CPU task fixed\nout/ligand_1.sdf\n"
    elif fault == "request":
        for n in ("recorded-1", "recorded-2"):
            files[n+"/request"] += b"\n"
    elif fault == "reader":
        report = json.loads(files["reader.out"])
        report["poses"][0]["pose_score"] = 99
        files["reader.out"] = (json.dumps(report, sort_keys=True) + "\n").encode()
    elif fault == "reply":
        files["recorded-1/response"] += b"0\n"
    else:
        for n in ("recorded-1", "recorded-2"):
            row = files[n+"/response"]
            old, new = {"both": (b"0 0 1\n", b"0 0 7\n"), "count": (b"poses 0 2", b"poses 0 3"),
                        "heavy": (b"2 0 0 0 0\n", b"2 0 0 1 0\n")}[fault]
            files[n+"/response"] = row.replace(old, new)
            assert files[n+"/response"] != row
        report = json.loads(files["reader.out"])
        report["response_sha256"] = audit.digest(files["recorded-1/response"])
        files["reader.out"] = (json.dumps(report, sort_keys=True) + "\n").encode()
    with pytest.raises(ValueError):
        audit.observed(*observations)


def test_installation_and_window_are_distinct():
    records = {"install-start": b"1.003000000\n", "installed": b"2.000000001\n",
               "search-end": b"2.500000000\n"}
    assert audit.clocks(records) == (1003000000, 2000000001, 2500000000)
    for bad in [b"2.000000001\n", b"1.000000000\n", b"2.50000000\n", b"2.500000000\n0"]:
        with pytest.raises(ValueError):
            audit.clocks({**records, "search-end": bad})


def test_instance_summary_bound_to_raw_costs_and_hashes():
    use = {"first.out": b"CPU task screen\n", "reader.out": b"example"}
    cost = dict(first=dict(elapsed_ns=300, user_us=1, system_us=0))
    common = dict(transfer="x", readback="y", engine="b", manifest="a", qualified=False,
                  config="c", install={}, costs=cost, poses=2, sdf="s", request="r", response="o",
                  dock_usage={})
    receipt = encode(dict(common, inputs={}, schema="private-1g9v-consumer-v1",
                          hashes={name: audit.digest(v) for name, v in use.items()}))
    pin = audit.digest(receipt)
    log = audit.export.report_bytes(dict(common, consumer=pin, dependency_install_ns=125))
    def reconcile(data, summary):
        audit.reconcile(data, common, {}, (pin+"\n").encode(), summary, 125)
    use["consumer.json"] = receipt
    reconcile(use, log)
    for wrong in [log.replace(b"125", b"126", 1), log.replace(b"false", b"0"),
                  log.replace(b"300", b"301")]:
        assert wrong != log
        with pytest.raises(ValueError):
            reconcile(use, wrong)
    with pytest.raises(ValueError):
        reconcile({**use, "first.out": b"changed"}, log)


def test_installation_must_match_independent_transfer(tmp_path):
    from tests.test_coverage_samples import fixture as make_elf
    make_elf(tmp_path)
    elf = (tmp_path / "dock").read_bytes()
    executable = audit.export.DOCK
    use = {"installed/"+executable: elf}
    info = dict(cpu=8, packages=audit.RUNTIME, python="3.12.2", elapsed_ns=12, installed_bytes=len(elf))
    use["install.json"] = encode(info)
    files = {executable: audit.digest(elf)}
    assert audit.installation(use, files, 8) == info
    for key, raw in [("installed/"+executable, elf+b"\0"),
                     ("install.json", encode(dict(info, installed_bytes=len(elf)+1))),
                     ("install.json", encode(dict(info, elapsed_ns=False)))]:
        with pytest.raises(ValueError):
            audit.installation({**use, key: raw}, files, 8)


def test_cli_hides_private_paths(tmp_path, capsys):
    private = str(tmp_path/"not-for-release")
    flags = [arg for name in ("transfer", "readback", "attempt", "config", "source", "ligand", "receptor")
             for arg in ("--"+name+"-sha256", "a"*64)]
    assert audit.main([private]*4 + flags) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "rejected" in captured.err and private not in captured.err
