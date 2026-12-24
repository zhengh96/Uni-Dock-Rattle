"""Synthetic single-ligand controls. No native or molecular data in this suite."""
from hashlib import sha256
import math
from pathlib import Path

import pytest


IDS = (7, 8, 9, 10, 12, 11)
POINTS = [(2, 0, 0), (1, 1, 0), (-1, 1, 0), (-2, 0, 0), (-1, -1, 0), (1, -1, 0)]
TARGET = (.25, -.125, .375)
ROOT = Path(__file__).resolve().parents[1]


def raw():
    rows = ["DOCK3 1 1234567 1 2 6 1 0 0 1.0 5.0 1 1 0 0.0 0.3 no 30.0 3.0 1.0 0 0 0 0 0",
            "RD3 -9 -9 -9 9 9 9 1", "1 0 0 0 0", "4 4 4 6 0 2 0 0", "1", "13 6 0 0 0"]
    sites = ["0 0 0 6 0 2 0 0"] * 13
    for i, (x, y, z) in zip(IDS, POINTS):
        sites[i] = f"{x} {y} {z} 6 0 2 0 1"
    bonds = [f"{a} {b}" for a, b in zip(IDS, IDS[1:]+IDS[:1])]
    return ("\n".join(rows + sites + bonds + ["0 0", "0", ""])).encode()


def reply(mode, distance):
    # Planar z normal gives exact squared alignment 9/14.
    ring = 0. if mode == "empty" else -(9*9/14)/(1+math.exp(3*(distance-1)))
    fields = [0.]*18 + [13, ring, ring if mode == "align" else 0.]
    sites = ["0 0 0"]*13
    for i, (x, y, z) in zip(IDS, POINTS):
        sites[i] = f"{x+distance+.25} {y-.125} {z+.375}"
    return ("\n".join(["poses 0 1", " ".join(map(str, fields)), *sites,
                       *(["2 0 0 0 0"]*13), "none", ""])).encode()


@pytest.fixture
def prepared(monkeypatch):
    from bench import ring_dock as r

    monkeypatch.setattr(r, "SOURCE", sha256(raw()).hexdigest())
    return r.prepare(raw())


def test_prepared_single_change_and_identity(prepared):
    from bench import ring_dock as r

    assert r.PLAN == sha256((ROOT/"docs/ring-dock-plan.md").read_bytes()).hexdigest()
    assert prepared.target == TARGET
    rows = prepared.packets
    assert rows["empty"] == raw().replace(b" no ", b" align ")
    assert rows["no"] == rows["align"].replace(b" align ", b" no ")
    assert rows["align"].endswith(b"0 1\n6 7 8 9 10 12 11 0.25 -0.125 0.375 1 2 3 1.0\n0\n")
    with pytest.raises(ValueError, match="digest"):
        r.prepare(raw() + b" ")


@pytest.mark.parametrize("before,after", [(b"0 0\n0\n", b"1 0\n0\n"),
                                          (b"10 12\n", b"10 11\n"),
                                          (b"2 0 0 6 0 2 0 1", b"2 0 0 6 0 2 0 0")])
def test_invalid_geometry_despite_new_digest(monkeypatch, before, after):
    from bench import ring_dock as r

    altered = raw().replace(before, after)
    assert altered != raw()
    monkeypatch.setattr(r, "SOURCE", sha256(altered).hexdigest())
    with pytest.raises(ValueError):
        r.prepare(altered)


def outputs():
    arm = {k: reply(k, 1 if k == "align" else 2) for k in ("align", "no", "empty")}
    return {"baseline": dict(arm), "candidate": dict(arm)}


def test_independent_bias_and_disabled_ring(prepared):
    from bench import ring_dock as r

    report = r.compare(prepared, outputs())
    assert report["different_ring_sites"] == {"no": 6, "empty": 6}
    assert set(report["absolute_error"]) == {"align", "no"}
    assert max(map(float, report["absolute_error"].values())) < 1e-14


@pytest.mark.parametrize("fault", ["divergence", "absent", "hydrogen-only", "same-mode",
                                   "inactive", "bad-bias", "bad-ring", "wrong-geometry",
                                   "nonfinite", "extra", "cut", "count"])
def test_failure_cases(prepared, fault):
    from bench import ring_dock as r

    pair = outputs()
    for name, arm in pair.items():
        if fault == "divergence" and name == "candidate":
            arm["align"] = arm["align"].replace(b"0.0 ", b"-0.0 ", 1)
        elif fault == "absent":
            del arm["empty"]
        elif fault == "hydrogen-only":
            arm["no"] = reply("no", 1).replace(b"0 0 0\n", b"1 0 0\n", 1)
        elif fault == "same-mode":
            arm["empty"] = reply("empty", 1)
        elif fault == "inactive":
            arm["align"] = reply("empty", 1)
        elif fault in ("bad-bias", "bad-ring"):
            rows = arm["no"].splitlines()
            scores = rows[1].split()
            scores[19 if fault == "bad-ring" else 20] = b"-1.0"
            rows[1] = b" ".join(scores)
            arm["no"] = b"\n".join(rows) + b"\n"
        elif fault == "wrong-geometry":
            arm["align"] = arm["align"].replace(b"3.25 ", b"4.25 ")
        elif fault == "nonfinite":
            arm["no"] = arm["no"].replace(b"0 0 0\n", b"nan 0 0\n", 1)
        elif fault == "extra":
            arm["align"] += b"none\n"
        elif fault == "cut":
            arm["align"] = arm["align"][:-7]
        elif fault == "count":
            arm["align"] = arm["align"].replace(b"poses 0 1", b"poses 0 0")
    with pytest.raises(ValueError):
        r.compare(prepared, pair)


def test_wrong_source_or_program_identity(tmp_path, monkeypatch):
    from bench import ring_dock as r

    root = tmp_path/"build"
    src = root/"project"
    for package in ("kernel", "gaussian", "dock", "physics"):
        (src/package).mkdir(parents=True)
        (src/package/"source").write_text("synthetic")
    revision = "0"*40
    old = r.source_digest(src)
    monkeypatch.setitem(r.BUILDS, "baseline", (revision, old))
    (root/"revision").write_text(revision+"\n")
    (root/"exit").write_text("0\n")
    observed = root/"observed"
    observed.mkdir()
    verdict = src/r.VERDICT
    verdict.parent.mkdir(parents=True)
    binary = b"\x7fELFsynthetic image for identity only"
    (observed/"dock").write_bytes(binary)
    verdict.write_bytes(binary)
    pin = sha256(binary).hexdigest()
    (observed/"binary.sha256").write_text(f"{pin}  {r.VERDICT}\n")
    assert r.image("baseline", root, pin) == binary
    with pytest.raises(ValueError):
        r.image("baseline", root, "0"*64)
    for path in [src/"physics/source", root/"exit", root/"revision", observed/"binary.sha256",
                 observed/"dock", verdict]:
        original = path.read_bytes()
        path.write_bytes(original + b"x")
        with pytest.raises(ValueError):
            r.image("baseline", root, pin)
        path.write_bytes(original)


def test_audit_requires_status_and_exact_input_per_mode(tmp_path, prepared):
    from bench import ring_dock as r

    pins = {"baseline": "a"*64, "candidate": "b"*64}
    for arm, replies in outputs().items():
        for mode, stdout in replies.items():
            folder = tmp_path/arm/mode
            folder.mkdir(parents=True)
            for f, data in {"request": prepared.packets[mode], "stdout": stdout,
                            "stderr": b"", "exit": b"0\n"}.items():
                (folder/f).write_bytes(data)
    assert len(r.audit(prepared, tmp_path, pins)["records"]) == 6
    folder = tmp_path/"candidate/align"
    for name, data in [("exit", b"timeout\n"), ("exit", b"1\n"), ("stderr", b"warning\n"),
                       ("request", prepared.packets["empty"])]:
        path = folder/name
        saved = path.read_bytes()
        path.write_bytes(data)
        with pytest.raises(ValueError):
            r.audit(prepared, tmp_path, pins)
        path.write_bytes(saved)
    (tmp_path/"unused").mkdir()
    with pytest.raises(ValueError):
        r.audit(prepared, tmp_path, pins)


def test_supplement_detects_doubled_tiny_energy(tmp_path, prepared):
    from bench import ring_dock as r

    pins = {"baseline": "a"*64, "candidate": "b"*64}
    for arm in pins:
        for mode, d in (("align", 17), ("no", 23), ("empty", 23)):
            folder = tmp_path/arm/mode
            folder.mkdir(parents=True)
            for f, data in {"request": prepared.packets[mode], "stdout": reply(mode, d),
                            "stderr": b"", "exit": b"0\n"}.items():
                (folder/f).write_bytes(data)
    summary = tmp_path/"summary.json"
    summary.write_bytes(r.encoded(r.audit(prepared, tmp_path, pins)))
    pin = sha256(summary.read_bytes()).hexdigest()
    assert max(r.verify(prepared, tmp_path, pins, pin).values()) < 1e-14
    with pytest.raises(ValueError, match="summary digest"):
        r.verify(prepared, tmp_path, pins, "0"*64)
    summary.unlink()
    for arm in pins:
        path = tmp_path/arm/"align/stdout"
        lines = path.read_bytes().splitlines()
        fields = lines[1].split()
        fields[19] = fields[20] = str(2*float(fields[19])).encode()
        lines[1] = b" ".join(fields)
        path.write_bytes(b"\n".join(lines)+b"\n")
    # This passes the fixed absolute tolerance even with an error of 100%.
    summary.write_bytes(r.encoded(r.audit(prepared, tmp_path, pins)))
    with pytest.raises(ValueError, match="relative error"):
        r.verify(prepared, tmp_path, pins, sha256(summary.read_bytes()).hexdigest())
