"""Synthetic receipt and route controls. No native image is needed here."""

import hashlib
import math
import subprocess

import pytest


def test_coverage_and_strain_isolation():
    from bench import offset_native as n

    panel, exclusions = n.requests()
    assert len(panel) == 38
    assert sum(case.grid for case, _ in panel) == 18
    assert set(exclusions) == {"weight-overflow", "active-small-normal", "skip-small-normal"}
    assert "weight" in exclusions["weight-overflow"]
    assert "scan only" in exclusions["active-small-normal"]
    for case, data in panel:
        assert data.startswith(b"RD3 ")
        assert len(case.ligand.penalties) == 1
        assert case.lookup == (case.grid,)*4
        assert case.pocket["size_y"] > 2*abs(case.ligand.atoms[3].xyz[1])
        contacts = n.exact_contacts(case.pocket, case.receptor, case.ligand)
        assert not (contacts.pairs or contacts.inter or contacts.intra)
    req = {case.name: data for case, data in panel if case.grid}
    assert req["drop-1"] != req["drop--1"]
    assert req["plane"] != req["adjacent"]


def test_stale_digest_or_swapped_verdict_cannot_launch(tmp_path, monkeypatch):
    from bench import offset_native as n

    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: pytest.fail("unexpected execution"))
    image, verdict = tmp_path/"program", tmp_path/"verdict"
    image.write_bytes(b"not a native program")
    verdict.write_bytes(b"other")
    with pytest.raises(ValueError, match="identity"):
        n.panel(image, verdict, hashlib.sha256(image.read_bytes()).hexdigest(), tmp_path/"wrong")
    verdict.write_bytes(image.read_bytes())
    with pytest.raises(ValueError, match="identity"):
        n.panel(image, verdict, "f"*64, tmp_path/"stale")
    with pytest.raises(ValueError, match="request"):
        n.panel(image, verdict, "f"*64, tmp_path/"input", "0"*64)


def test_raw_failure_preserved_and_timeout_separate(tmp_path, monkeypatch):
    from bench import offset_native as n

    (case, data), *_ = n.requests()[0]
    root = tmp_path/"first"
    def fail(*args, **kwargs):
        return subprocess.CompletedProcess([], 2, b"partial", b"nonfinite gradient\n")
    monkeypatch.setattr(subprocess, "run", fail)
    row = n.collect(tmp_path/"unused", case, data, root)
    assert row["exit"] == 2 and row["status"] == "failed"
    assert (root/"request").read_bytes() == data
    assert (root/"stdout").read_bytes() == b"partial"
    assert (root/"stderr").read_bytes() == b"nonfinite gradient\n"
    with pytest.raises(FileExistsError):
        n.collect(tmp_path/"unused", case, data, root)

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("synthetic", 10, output=b"first line")
    monkeypatch.setattr(subprocess, "run", timeout)
    row = n.collect(tmp_path/"unused", case, data, tmp_path/"second")
    assert row["status"] == "timeout"
    assert (tmp_path/"second"/"stdout").read_bytes() == b"first line"


def test_sign_changes_inside_the_absolute_allowance():
    from bench import offset_native as n

    want = (0.,)*10 + (0., 1.e-25, -.3)
    seen = (0.,)*10 + (-1.e-25, 0., .3)
    assert n.differences(want, seen) == {"sign": [10, 11, 12], "magnitude": [12]}
    with pytest.raises(ValueError):
        n.differences(want, (*seen[:-1], math.nan))


@pytest.mark.parametrize("fault", ["missing-trace", "wrong-route", "mismatch", "none"])
def test_probe_must_supply_both_streams(tmp_path, monkeypatch, fault):
    from bench import offset_native as n

    case, data = next((c, d) for c, d in n.requests()[0] if c.grid and c.name == "coplanar")
    stdout = b"grid 1\nheavy 0\npairs\nlookup 1 1 1 1\ninter\nintra\nequal\nvalues" + b" 0"*13 + b"\n"
    stderr = b"rows 1 4\n" + b"".join(f"row {i} 1 0 0 0 0\n".encode() for i in range(4))
    if fault == "missing-trace":
        stderr = b""
    elif fault == "wrong-route":
        stderr = stderr.replace(b"row 0 1", b"row 0 0")
    elif fault == "mismatch":
        stdout = stdout.replace(b"equal", b"missing")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess([], 0, stdout, stderr))
    row = n.collect(tmp_path/"unused", case, data, tmp_path/"case")
    assert row["status"] == ("ok" if fault == "none" else "invalid")
