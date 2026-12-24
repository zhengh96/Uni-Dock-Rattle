"""Synthetic checks of frozen bytes, alternate branches and negative receipts."""

import hashlib
import json
import math
import subprocess
import sys

import pytest


def target(status="active", frame="retain", energy=1e-24, dz=.5):
    return dict(status=status, frame=frame, reference=[energy]+[0.]*11+[dz])


def test_diagnostic_separates_energy_loss_and_missing_rate():
    from bench.tolerance_oracle_native import compare

    want = target()
    ok = compare(want, [0.]*12+[.5])
    assert ok["effect"] == "compatible-active"
    assert ok["positive_energy_lost"] and ok["sign"] == [0] and not ok["magnitude"]
    assert len(ok["errors"]) == 13
    assert compare(want, [0.]*13)["effect"] == "lost-slope"
    assert compare(want, [0.]*12+[-.5])["effect"] == "reversed"
    assert compare(want, [0.]*11+[.5, 0.])["effect"] == "orthogonal"
    assert compare(target("flat", energy=0., dz=0.), [0.]*12+[1e-30])["effect"] == "extra-rise"
    skip = target(frame="skip", energy=0., dz=0.)
    assert compare(skip, [0.]*13)["effect"] == "skipped-zero"
    assert compare(skip, [1e-100]+[0.]*12)["effect"] == "nonzero-skip"
    assert compare(dict(want, reference=None), [0.]*13)["effect"] == "unresolved"
    for bad in ([0.]*12, [0.]*12+[math.nan]):
        with pytest.raises(ValueError):
            compare(want, bad)


def test_extreme_values_do_not_hide_a_reversal_or_break_json():
    from bench.tolerance_oracle_native import compare

    maximum = sys.float_info.max
    result = compare(target(dz=maximum), [0.]*12+[-maximum])
    assert result["effect"] == "reversed" and result["magnitude"] == [12]
    assert result["errors"][12]["relative"] == 2.
    json.dumps(result, allow_nan=False)
    assert compare(target(dz=math.ulp(0.)), [0.]*12+[math.ulp(0.)])["effect"] == "compatible-active"


def test_threshold_does_not_mask_branch_errors_or_unknowns():
    from bench.tolerance_oracle_native import compare, summarize

    small = target(dz=1.e-20)
    loss = compare(small, [0.]*13)
    assert not loss["magnitude"]
    assert summarize({"test": loss})["exit"] == 1
    uncertain = compare(dict(small, reference=None), [0.]*13)
    assert summarize({"test": uncertain})["exit"] == 3
    assert summarize({"test": loss, "err": {"effect": "rejected"}})["exit"] == 2


def test_domain_is_exact_and_independent_of_observations(tmp_path):
    from bench.tolerance_oracle import export
    from bench.tolerance_oracle_native import stratum

    export(tmp_path/"frozen")
    rows = json.loads((tmp_path/"frozen/expected.json").read_text())["rows"]
    assert stratum(rows["plane"]) == "local"
    for key in ("adjacent", "short-axis", "false-overflow"):
        assert stratum(rows[key]) == "outside"
    assert stratum(rows["skip-small-normal"]) == "skip"
    assert stratum(dict(rows["plane"], status="unresolved")) == "unresolved"


@pytest.mark.parametrize("fault", ["expectation", "packet", "program", "verdict", "extra"])
def test_refuse_drift_before_any_execution(tmp_path, monkeypatch, fault):
    from bench.tolerance_oracle import export
    from bench.tolerance_oracle_native import run

    def forbid(*args, **kwargs):
        pytest.fail("unverified launch")
    monkeypatch.setattr(subprocess, "run", forbid)
    dest, root = tmp_path/"out", tmp_path/"frozen"
    export(root)
    image = tmp_path/"program"
    verdict = tmp_path/"verdict"
    raw = b"\x7fELFsynthetic"
    digest = hashlib.sha256(raw).hexdigest()
    image.write_bytes(raw if fault != "program" else b"wrong")
    verdict.write_bytes(raw if fault != "verdict" else b"wrong")
    if fault == "expectation":
        (root/"expected.json").write_text("{}")
    elif fault == "packet":
        (root/"rise-1/request").write_bytes((root/"drop-1/request").read_bytes())
    elif fault == "extra":
        (root/"bonus").mkdir()
    with pytest.raises(ValueError):
        run(root/"expected.json", image, verdict, digest, dest)
    assert (dest/"failure.txt").exists()
    with pytest.raises(FileExistsError):
        run(root/"expected.json", image, verdict, digest, dest)


def test_failure_not_removed_from_the_denominator(tmp_path, monkeypatch):
    from bench.tolerance_oracle import export
    from bench.tolerance_oracle_native import run

    dest, root = tmp_path/"out", tmp_path/"frozen"
    export(root)
    image, verdict = tmp_path/"program", tmp_path/"verdict"
    raw = b"\x7fELFsynthetic"
    image.write_bytes(raw)
    verdict.write_bytes(raw)
    def fail(*args, **kwargs):
        return subprocess.CompletedProcess([], 2, b"grid 1\nheavy 0\npairs", b"nonfinite gradient\n")
    monkeypatch.setattr(subprocess, "run", fail)
    report = run(root/"expected.json", image, verdict, hashlib.sha256(raw).hexdigest(), dest)
    assert report["counts"]["rejected"] == 31
    assert report["exit"] == 2 and len(report["rows"]) == 31
    assert report["rows"]["drop-1"]["status"] == "nonfinite-gradient"
    assert (dest/"attempts/drop-1/stderr").read_bytes() == b"nonfinite gradient\n"
    assert (dest/"inventory.sha256").is_file()
