"""No docking. Synthetic reports and a separately marked synthetic plan pin."""

from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bench import physical, redock, run, small_panel
from scripts import research


def digest(text):
    return sha256(text.encode()).hexdigest()


def pose(distance=1.0, **changes):
    return physical.classify(dict.fromkeys(physical.COLUMNS, True) | changes, distance)


def report(arm, plan, pin):
    job = dict(binary=plan[arm]["binary"], groups=["Astex"], systems=["Astex/" + k for k in plan["systems"]],
               seeds=plan["seeds"], affinity=[12], timeout=1800, platform="Linux-synthetic",
               runner=run.digest(Path(run.__file__)))
    if arm == "candidate":
        job["release"] = dict(build="rattle", cli=job["binary"], engine=plan[arm]["engine"],
                              manifest=plan[arm]["manifest"])
    rows = [dict(system=s, arm=arm, seed=1234567, status="ok", hit=True, poses=[pose(), pose(3.)],
                 initial_rmsd=2.5, crystal_sha256=digest(s+"c"), protein=plan["proteins"][s],
                 result_sha256=digest(arm+s), yaml_sha256=digest(s+"y"), sdf_sha256=digest(arm+s+"s"))
            for s in plan["systems"]]
    return dict(plan_sha256=pin, endpoint=plan["endpoint"], dataset=plan["dataset"], archive=plan["archive"],
                evaluator=run.digest(Path(small_panel.__file__)), physical=run.digest(Path(physical.__file__)),
                config=physical.CONFIG, columns=list(physical.COLUMNS), rmsd=redock.rmsd_metric(),
                packages=dict(posebusters="0.6.5", numpy="2.5.5", pandas="3.0.5", rdkit="2026.9.3"),
                job=job, rows=rows, complete=True)


@pytest.fixture
def data(tmp_path, monkeypatch):
    from bench import small_panel_pairs as pairs

    plan = research.read(Path(".agents/skills/scientific-research-design/assets/plan.json"))
    plan.update(id="UDR-20261220-AST-PILOT01", endpoint=small_panel.ENDPOINT,
                dataset=digest("dataset"), archive=digest("archive"),
                reference=dict(binary=digest("ref")),
                candidate=dict(binary=digest("cli"), engine=digest("engine"), manifest=digest("manifest")),
                proteins={s: digest("protein" + s) for s in plan["systems"]})
    path = tmp_path / "plan.json"
    run.save(plan, path)
    pin = run.digest(path)
    # This branch has no study artifacts. Rebind only the external plan digest for unit tests.
    monkeypatch.setattr(pairs, "PLAN_SHA256", pin)
    return SimpleNamespace(plan=path, ref=report("reference", plan, pin),
                           cand=report("candidate", plan, pin), dest=tmp_path / "paired")


def combine(data, *, exit_code=0, stale=False):
    from bench import small_panel_pairs as pairs

    args = [data.plan, run.digest(data.plan)]
    for name, obj in [("left", data.ref), ("right", data.cand)]:
        path = data.plan.parent / (name + ".json")
        obj.setdefault("job_sha256", digest(json.dumps(obj["job"], sort_keys=True, indent=2) + "\n"))
        run.save(obj, path)
        args.extend((path, run.digest(path)))
    if stale:
        args[3] = args[5]
    assert pairs.main(list(map(str, [*args, data.dest]))) == exit_code
    summary = research.read(data.dest / "summary.json")
    ledger = data.dest / "ledger.json"
    assert summary["reference_sha256"] == args[3] and summary["candidate_sha256"] == args[5]
    assert research.read(ledger)["rows"] == data.ref["rows"] + data.cand["rows"]
    research.checked_pairs(research.read(data.plan), args[1], ledger, summary["ledger_sha256"])
    return summary


def test_gain_does_not_cancel_loss_and_second_order_statistic(data):
    # Reference loses a hit on 1G9V even though candidate gains a hit on 1S19.
    data.cand["rows"][0].update(hit=False, poses=[pose(2.), pose()])
    data.ref["rows"][1].update(hit=False, poses=[pose(bond_angles=False), pose()])
    data.cand["rows"][2]["poses"][0] = pose(1.9999, **{physical.PB_RMSD: False})
    summary = combine(data)
    assert summary["decision"] == "refuted" and summary["complete"]
    assert summary["systems"] == dict(lost=["1G9V"], gained=["1S19"], both=["2BSM"], neither=[])
    assert summary["counts"] == dict(lost=1, gained=1, both=1, neither=0)
    assert summary["difference_pp"] == 0
    assert summary["bootstrap"]["sorted_net_hits"] == [-3] + [-2]*3 + [-1]*6 + [0]*7 + [1]*6 + [2]*3 + [3]
    assert summary["bootstrap"]["lower_95_pp"] == pytest.approx(-200/3)
    with pytest.raises(FileExistsError):
        combine(data)


@pytest.mark.parametrize("base,decision", [(True, "retained_on_these_runs"), (False, "inconclusive")])
def test_positive_conclusion_requires_reference_hits(data, base, decision):
    if not base:
        for row in data.ref["rows"]:
            row.update(hit=False, poses=[pose(3.)])
    summary = combine(data)
    assert summary["decision"] == decision
    assert summary["difference_pp"] == summary["bootstrap"]["lower_95_pp"] == (0 if base else 100)


@pytest.mark.parametrize("which", ["reference", "candidate"])
def test_incomplete_records_count_as_misses(data, which):
    arm = data.ref if which == "reference" else data.cand
    arm["complete"] = False
    for row, status in zip(arm["rows"], ["missing", "timeout", "failed"], strict=True):
        row.update(hit=False, status=status, error="synthetic")
        if status == "failed":
            row["poses"][1] = pose(internal_energy=None)
        else:
            for key in ("poses", "initial_rmsd", "sdf_sha256", "protein", "crystal_sha256"):
                del row[key]
            if status == "missing":
                row["result_sha256"] = None
                del row["yaml_sha256"]
    summary = combine(data, exit_code=1)
    assert not summary["complete"] and summary["hits"][which] == [0, 3]
    assert summary["decision"] == ("refuted" if which == "candidate" else "inconclusive")


def test_incomplete_with_observed_reference_hits_cannot_support_retention(data):
    data.cand["complete"] = False
    data.cand["rows"][0].update(hit=False, status="failed", error="unknown", poses=[pose(bond_lengths=None)])
    data.ref["rows"][0].update(hit=False, poses=[pose(3.)])
    assert combine(data, exit_code=1)["decision"] == "inconclusive"


def test_unscorable_pose_counts_stay_unknown_and_losses_survive(data):
    data.cand["complete"] = False
    row = data.cand["rows"][0]
    for key in ("poses", "protein", "crystal_sha256"):
        del row[key]
    row.update(status="failed", error="unscorable", hit=False)
    summary = combine(data, exit_code=1)
    assert summary["decision"] == "refuted"
    assert summary["difference_pp"] == pytest.approx(-100/3)
    pair = summary["diagnostics"]["1G9V"]
    assert pair["candidate"]["pose_count"] is None and pair["candidate"]["rank_one"] is None
    assert pair["reference"]["pose_count"] == 2
    assert pair["reference"]["rank_one"] == data.ref["rows"][0]["poses"][0]


def test_one_yaml_cannot_represent_two_different_complexes(data):
    for report in (data.cand, data.ref):
        report["rows"][0]["yaml_sha256"] = report["rows"][1]["yaml_sha256"]
    with pytest.raises(ValueError, match="YAML"):
        combine(data)


@pytest.mark.parametrize("case", [
    "plan", "report", "plan_link", "endpoint", "dataset", "launcher", "engine", "manifest", "job",
    "runner", "cpu", "cpu_bool", "host", "timeout", "source", "config", "version", "columns", "arm",
    "seed", "absent", "duplicate", "missing_digest", "yaml", "protein", "crystal", "initial", "both_wrong",
    "rank", "physical", "unknown", "flags", "bad_hit", "complete", "empty", "result_reuse",
])
def test_unverifiable_or_inconsistent_pair_is_rejected(data, case):
    other = digest("changed")
    report = data.cand
    job = report["job"]
    first = report["rows"][0]
    if case == "plan":
        run.save(dict(research.read(data.plan), analysis="first of 27"), data.plan)
    if case in {"plan_link", "endpoint", "dataset", "source", "job", "config"}:
        report[{"plan_link": "plan_sha256", "source": "evaluator", "job": "job_sha256"}.get(case, case)] = other
    if case in {"engine", "manifest"}:
        job["release"][case] = other
    if case == "launcher":
        job["binary"] = job["release"]["cli"] = other
    if case in {"runner", "cpu", "cpu_bool", "host", "timeout"}:
        job.update({"cpu": dict(affinity=[7]), "cpu_bool": dict(affinity=[True]),
                    "host": dict(platform="Linux-other"), "runner": dict(runner=other),
                    "timeout": dict(timeout=1800.0)}[case])
    if case == "version":
        report["packages"]["rdkit"] = "other"
    if case == "columns":
        report["columns"].reverse()
    if case == "arm":
        first["arm"] = "reference"
    if case == "seed":
        first["seed"] = 1234567.0
    if case == "absent":
        report["rows"].pop()
    if case == "duplicate":
        report["rows"][1] = first
    if case == "missing_digest":
        del first["result_sha256"]
    if case in {"yaml", "crystal"}:
        first[case+"_sha256"] = other
    if case in {"protein", "both_wrong"}:
        first["protein"] = other
        if case == "both_wrong":
            data.ref["rows"][0]["protein"] = other
    if case == "initial":
        first["initial_rmsd"] = 1.5
    if case == "rank":
        first["poses"] = [pose(2.), pose()]
    if case == "physical":
        first["poses"] = [pose(internal_energy=False), pose()]
    if case == "unknown":
        first["poses"][1] = pose(**{physical.PB_RMSD: None})
    if case == "flags":
        first["poses"][1]["failed"] = ["unlisted"]
        first["poses"][1].update(valid=False, pb_joint=False)
    if case == "bad_hit":
        first["hit"] = 1
    if case == "complete":
        report["complete"] = False
    if case == "empty":
        first["poses"] = []
    if case == "result_reuse":
        first["result_sha256"] = data.ref["rows"][0]["result_sha256"]
    with pytest.raises(ValueError):
        combine(data, stale=case == "report")
    assert not data.dest.exists()
