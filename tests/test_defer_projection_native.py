"""Synthetic ledgers for checking the native comparator, without a compiler."""
from hashlib import sha256
import json

import pytest

from bench import defer_projection_native as native


def tape():
    # One rigid atom at the origin, zero trial steps. Exercise the two-chain
    # schedule including the reset of the Monte Carlo decisions on chain 2.
    xyz = b"[0, 0, 0]"
    pose = b"(" + xyz + b", " + xyz + b", [])"
    chart = b"[0, 0, 0, 0, 0, 0]"
    solve = (b"B 0 false 6\nC 0 " + pose + b" " + xyz + b"\n@project\nI 0 0 "
             + chart + b"\nS 1 0 0 0 Gradient " + pose + b" " + chart + b"\n")
    chain = solve + (solve + b"M 1 false true false\n") * 3
    log = chain * 2 + (b"F\n" + solve.replace(b"false 6", b"false 2")) * 2
    row = b" 0" * 18 + b" 1 0 0\n 0 0 0\n 0 0 0 0 0\nnone\n"
    reply = b"poses 0 2\n" + row * 2
    return {arm: (reply, log if arm in ("control", "defer", "poison") else b"")
            for arm in ("plain", "control", "defer", "poison", "candidate")}


def test_native_schedule_and_raw_baselines():
    runs = tape()
    case = next(c for c in native.synthetic() if c.name == "rigid-1")
    assert native.check(case, runs)["search_calls"] == 8
    for key in runs:
        with pytest.raises(ValueError):
            native.check(case, {k: v for k, v in runs.items() if k != key})
        out, log = runs[key]
        with pytest.raises(ValueError):
            native.check(case, {**runs, key: (out + b" ", log)})
        with pytest.raises(ValueError):
            native.check(case, {**runs, key: (out, log + b"bad\n")})
    # A common tape error or truncation is invisible to pairwise comparison.
    for token in (b"M 1 false true false\n", b"F\n", b"[0, 0, 0]", b"none\n"):
        corrupted = {k: (out.replace(token, b"", 1), log.replace(token, b"", 1))
                     for k, (out, log) in runs.items()}
        with pytest.raises(ValueError):
            native.check(case, corrupted)


@pytest.mark.parametrize("event", (b"M", b"M 1 true true false", b"M 1 false false false",
                                   b"M 1 false true true"))
def test_tied_monte_carlo_decision_must_be_possible(event):
    case = next(c for c in native.synthetic() if c.name == "rigid-1")
    bad = {k: (out, log.replace(b"M 1 false true false", event, 1))
           for k, (out, log) in tape().items()}
    with pytest.raises(ValueError):
        native.check(case, bad)


def test_equal_deferral_counts_with_different_locations():
    case = next(c for c in native.synthetic() if c.name == "rigid-1")
    runs = tape()
    # Two distinct finite trial rejections in the same solve, represented
    # by the words for alpha = 1, 1/2 and a negative predicted decrease.
    trial = (b"T 4607182418800017408 13830554455654793216 true [0, 0, 0, 0, 0, 0]\n"
             b"C 0 ([0, 0, 0], [0, 0, 0], []) [0, 0, 0]\n@project\nR 0 false\n")
    second = trial.replace(b"4607182418800017408", b"4602678819172646912")
    for arm in ("control", "defer", "poison"):
        out, log = runs[arm]
        rejected = trial + second
        if arm != "control":
            rejected = rejected.replace(b"@project", b"@screen\n@project")
            parts = rejected.split(b"@project")
            left, right = ((b"@defer", b"@project") if arm == "defer"
                           else (b"@project", b"@defer"))
            rejected = parts[0] + left + parts[1] + right + parts[2]
        runs[arm] = out, log.replace(b"S 1 0", rejected + b"S 3 0", 1)
    with pytest.raises(ValueError, match="poison"):
        native.check(case, runs)


def test_one_chain_dimensions_and_input_pin(monkeypatch):
    raw = b"DOCK3 1 1234567 64 20 24 5 1 0\nunchanged 64\n"
    with pytest.raises(ValueError, match="digest"):
        native.disclosed(raw)
    expected = raw.replace(b" 64 ", b" 1 ", 1)
    monkeypatch.setattr(native, "ARCHIVE", sha256(raw).hexdigest())
    monkeypatch.setattr(native, "REDUCED", sha256(expected).hexdigest())
    case = native.disclosed(raw)
    assert case.packet == expected
    assert (case.solves, case.refinements) == (20, 1)
    with pytest.raises(ValueError):
        native.check(case, tape())


def test_wrong_arm_or_changed_source_is_rejected(tmp_path, monkeypatch):
    project = tmp_path / "project"
    obs = tmp_path / "observed"
    obs.mkdir()
    (project / "physics").mkdir(parents=True)
    source = project / "physics/probe"
    source.write_bytes(b"diagnostic")
    files = {"physics/probe": sha256(source.read_bytes()).hexdigest()}
    manifest = obs / "sources.json"
    manifest.write_text(json.dumps(files))
    pin = sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    monkeypatch.setitem(native.SOURCES, "control", pin)
    native.check_sources(tmp_path, "control")
    with pytest.raises(ValueError, match="source"):
        native.check_sources(tmp_path, "defer")
    source.write_bytes(b"other")
    with pytest.raises(ValueError, match="source"):
        native.check_sources(tmp_path, "control")
    manifest.write_text(json.dumps({"physics/probe": sha256(b"other").hexdigest()}))
    with pytest.raises(ValueError, match="source"):
        native.check_sources(tmp_path, "control")


def test_synthetic_suite_is_pinned(monkeypatch):
    packets = list(native.overlay.synthetic_packets())
    assert len(list(native.synthetic())) == 8
    monkeypatch.setattr(native.overlay, "synthetic_packets", lambda: iter(packets[:-1]))
    with pytest.raises(ValueError, match="packet"):
        list(native.synthetic())


def test_the_public_subset_requires_explicit_selection(tmp_path):
    args = [str(tmp_path / "builds"), str(tmp_path / "replay")]
    with pytest.raises(SystemExit):
        native.arguments(args)
    with pytest.raises(SystemExit):
        native.arguments(args + ["--synthetic-only", "--archive", "other"])
    assert native.arguments(args + ["--synthetic-only"]).archive is None
    assert native.arguments(args + ["--archive", "packet"]).archive.name == "packet"


def test_build_rejects_a_substituted_phase(tmp_path):
    from bench import defer_projection_build as build
    phase = ["rattle", "bodies", "--crate-name", "physics", "--threads", "1"]
    for key in native.PHASES:
        (tmp_path / (key + ".argv")).write_text(json.dumps(phase))
    with pytest.raises(ValueError, match="actions"):
        build.commands(tmp_path)
