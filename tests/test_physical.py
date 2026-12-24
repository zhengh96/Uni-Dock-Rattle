import pytest

from bench.physical import PB_RMSD, classify, summarize


def flags(**changes):
    data = {f"check_{i}": True for i in range(27)}
    data[PB_RMSD] = True
    return data | changes


def test_valid_and_native_must_be_same_pose():
    bad = classify(flags(check_0=False), 1.5)
    far = classify(flags(**{PB_RMSD: False}), 2.7)
    good = classify(flags(), 0.8)
    grouped = summarize({"a": dict(poses=[bad, far]), "b": dict(poses=[far, good])})
    assert grouped["poses"] == 4
    assert grouped["top1"] == dict(valid=1, strict=1, strict_joint=0, pb_joint=0)
    assert grouped["top5"] == dict(valid=2, strict=2, strict_joint=1, pb_joint=1)
    assert grouped["failed_checks"] == {"check_0": 1, PB_RMSD: 2}


def test_strict_rmsd_and_missing_results():
    boundary = classify(flags(), 2.)
    assert boundary["pb_joint"] and not boundary["strict_joint"]
    missing = classify(flags(check_2=None), 1.)
    assert not missing["valid"] and not missing["pb_joint"] and missing["unknown"] == ["check_2"]
    with pytest.raises(ValueError, match="nonboolean"):
        classify(flags(check_3="False"), 1.)
    with pytest.raises(ValueError, match="columns"):
        classify({"check": True}, 0.)
    with pytest.raises(ValueError, match="RMSD"):
        classify(flags(), float("nan"))


def test_joint_count_must_follow_raw_checks_on_resume():
    row = classify(flags(check_1=False), 1.0)
    row["strict_joint"] = True
    with pytest.raises(ValueError, match="inconsistent"):
        summarize({"a": dict(poses=[row])})


@pytest.mark.parametrize("change", ["rank", "rmsd", "columns", "missing", "duplicated",
                                     "unknown", "protein", "nonboolean"])
def test_reject_inconsistent_pose_cache(change):
    from bench.physical import COLUMNS, validate_record

    columns = list(COLUMNS)
    good = dict.fromkeys(columns, True)
    record = dict(columns=columns.copy(), protein="sha", poses=[
        classify(good | {columns[1]: False}, 1.1), classify(good, 1.5)])
    expected = [dict(rmsd=1.1), dict(rmsd=1.5)]
    validate_record(record, expected, "sha")
    row = record["poses"][0]
    if change == "rank":
        record["poses"].reverse()
    if change == "rmsd":
        row["rmsd"] += 1e-12
    if change == "columns":
        record["columns"][2] = "other"
    if change == "missing":
        record["poses"].pop()
    if change == "duplicated":
        row["failed"] *= 2
    if change == "unknown":
        row["unknown"] = [columns[1]]
    if change == "protein":
        record["protein"] = "wrong"
    if change == "nonboolean":
        row["valid"] = 0
    with pytest.raises(ValueError):
        validate_record(record, expected, "sha")


def test_report_requires_each_stored_rank_and_exact_recomputed_summary():
    from copy import deepcopy
    from bench.physical import COLUMNS, verify_report

    row = classify(dict.fromkeys(COLUMNS, True), 0.5)
    records = {"panel/a": dict(identity="id", protein="rec", poses=[row])}
    protocol = dict(seed=12)
    original = dict(protocol=protocol, columns=list(COLUMNS), summary=summarize(records), records=records)
    for field in ("identity", "rmsd", "summary", "protocol", "roster", "unknown"):
        trial = deepcopy(original)
        if field == "identity":
            trial["records"]["panel/a"]["identity"] = "other"
        if field == "rmsd":
            trial["records"]["panel/a"]["poses"][0]["rmsd"] = 1.5
        if field == "summary":
            trial["summary"]["top1"]["valid"] = 4
        if field == "protocol":
            trial["protocol"]["seed"] += 1
        if field == "roster":
            del trial["records"]["panel/a"]
        if field == "unknown":
            trial["records"]["panel/a"]["poses"][0]["unknown"] = [COLUMNS[0]]
        with pytest.raises(ValueError):
            verify_report(trial, protocol, records)
    verify_report(original, protocol, records)
