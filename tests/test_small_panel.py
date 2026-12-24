"""Synthetic archived runs. Real SDF and RMSD, simulated PoseBusters results."""

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
import yaml

from bench import corpus, physical, run
from scripts import research


ENDPOINT = ("Rank-one pose with symmetry-corrected receptor-frame heavy-atom RMSD < 2 angstrom "
            "and all 27 non-RMSD PoseBusters checks passed on that same pose")
SDF = Path("tests/fixtures/single-pose.sdf").read_text()


class Checks:
    """Simulate the table only. Index each check by its SDF offset."""

    def __init__(self):
        self.changes = {}

    def bust(self, output, crystal, rec):
        assert crystal.read_text() == SDF
        code = rec.read_text()
        entries = []
        for i in range(2):
            tests = dict.fromkeys(physical.COLUMNS, True) | self.changes.get((code, i), {})
            entries.append(((str(output), "synthetic", i), SimpleNamespace(to_dict=tests.copy)))

        class Columns(list):
            is_unique = True

        class Table(list):
            columns = Columns(physical.COLUMNS)
            iterrows = list.__iter__

        return Table(entries)


def signed(data):
    return hashlib.sha256(data.encode()).hexdigest()


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    checker = Checks()
    monkeypatch.setattr(physical, "checker", lambda: checker)
    monkeypatch.setattr(physical, "version", lambda _: "synthetic")
    plan = research.read(Path(".agents/skills/scientific-research-design/assets/plan.json"))
    plan.update(endpoint=ENDPOINT, systems=["1S19", "1G9V", "2BSM"], seeds=[7])
    keys = sorted("Astex/" + code for code in plan["systems"])
    files = tmp_path / "runs"
    job = dict(systems=keys, groups=["Astex"], seeds=[7], platform="test", affinity=[12],
               timeout=10, binary="a"*64, runner=run.digest(Path(run.__file__)))
    fingerprint = run.claim(files, job)
    archive = tmp_path / "test.zip"
    systems = {"Astex/1XXX": {}}
    with ZipFile(archive, "w") as z:
        for key in keys:
            code = key.split("/")[1]
            prefix = f"{corpus.ROOT}molecular_docking/{key}/"
            native = prefix + f"{code}_ligand.sdf"
            z.writestr(native, SDF)
            z.writestr(prefix + "ligand_prepared.sdf", SDF)
            z.writestr(prefix + f"{code}_protein_cleaned.pdb", code)
            grid = dict(center_x=1, center_y=2, center_z=3, size_x=25, size_y=25, size_z=25)
            spec = dict(crystal=native, crystal_sha256=signed(SDF), grid=grid,
                        ligand=signed(code), receptor="b"*64, molecules={"synthetic": {}})
            systems[key] = spec
            work = files / "7" / key
            (work / "out").mkdir(parents=True)
            cfg = run.config(tmp_path / "inputs" / key, 7, grid=grid)
            request = dict(config=cfg, inputs={"ligand.dms": spec["ligand"], "receptor.dms": spec["receptor"],
                                               "grid.json": signed(json.dumps(grid, sort_keys=True))})
            (work / "input.yaml").write_text(yaml.safe_dump(cfg))
            # A perfect later pose precedes rank zero in file order.
            second = SDF.replace("ud2_pose_index>  (1)\n0", "ud2_pose_index>  (1)\n1")
            first = SDF.replace("3.0000", "5.0000" if code == "2BSM" else "4.9999")
            (work / "out/a.sdf").write_text(second + first)
            run.save(dict(request=request, job=fingerprint, returncode=0, elapsed_ns=100,
                          **run.collect(work)), work / "result.json")
    monkeypatch.setattr(corpus, "SHA", run.digest(archive))
    monkeypatch.setitem(corpus.ROSTERS, "Astex", signed("\n".join(sorted(systems))))
    manifest = tmp_path / "evaluation.json"
    run.save(dict(archive=corpus.SHA, systems=systems, errors={}), manifest)
    plan["dataset"] = run.digest(manifest)
    path = tmp_path / "plan.json"
    run.save(plan, path)
    return SimpleNamespace(plan=path, manifest=manifest, runs=files, archive=archive,
                           dest=tmp_path / "assessed", flags=checker.changes,
                           first=files / "7/Astex/1S19/result.json")


def evaluate(p, *, code=0, digest=None):
    from bench import small_panel

    command = [p.plan, digest or run.digest(p.plan), p.archive, p.manifest, p.runs, p.dest]
    assert small_panel.main(list(map(str, command))) == code
    return research.read(p.dest / "report.json")


def test_rank_zero_join_and_frozen_order(pilot):
    pilot.flags["1G9V", 1] = {"bond_lengths": False}
    pilot.flags["1S19", 1] = {physical.PB_RMSD: False}
    report = evaluate(pilot)
    assert report["plan_sha256"] == run.digest(pilot.plan)
    assert report["endpoint"] == ENDPOINT
    assert report["job_sha256"] == run.digest(pilot.runs / "job.json")
    assert [(r["arm"], r["system"], r["seed"], r["status"], r["hit"]) for r in report["rows"]] == [
        ("reference", "1S19", 7, "ok", True),
        ("reference", "1G9V", 7, "ok", False),
        ("reference", "2BSM", 7, "ok", False)]
    near, bad, boundary = report["rows"]
    assert near["poses"][0]["rmsd"] == pytest.approx(1.9999)
    assert near["poses"][0]["failed"] == [physical.PB_RMSD]
    assert bad["poses"][1]["strict_joint"]
    assert boundary["poses"][0]["rmsd"] == 2
    assert near["protein"] == signed("1S19") and near["result_sha256"] == run.digest(pilot.first)
    with pytest.raises(FileExistsError):
        evaluate(pilot)


def test_candidate_and_all_seeds(pilot):
    import shutil

    plan = research.read(pilot.plan)
    plan["seeds"].append(9)
    run.save(plan, pilot.plan)
    job = pilot.runs / "job.json"
    run.save(dict(research.read(job), seeds=[7, 9],
                  release=dict(build="rattle", engine="e"*64, manifest="f"*64, cli="a"*64)), job)
    shutil.copytree(pilot.runs / "7", pilot.runs / "9")
    for path in pilot.runs.rglob("result.json"):
        row = research.read(path)
        row["job"] = run.digest(job)
        cfg = row["request"]["config"]
        cfg["Advanced"]["seed"] = int(path.parents[2].name)
        path.with_name("input.yaml").write_text(yaml.safe_dump(cfg))
        run.save(row, path)
    rows = evaluate(pilot)["rows"]
    assert {(r["arm"], r["system"], r["seed"]) for r in rows} == {
        ("candidate", x, s) for x in plan["systems"] for s in plan["seeds"]}
    assert len(rows) == 6


def test_incomplete_rows_are_retained(pilot):
    pilot.first.unlink()
    timeout = pilot.runs / "7/Astex/1G9V/result.json"
    result = research.read(timeout)
    run.save(dict(job=result["job"], request=result["request"], elapsed_ns=100,
                  error="Command '['ud2', 'input.yaml']' timed out after 10 seconds"), timeout)
    pilot.flags["2BSM", 1] = {"internal_energy": None}
    rows = evaluate(pilot, code=1)["rows"]
    assert [r["status"] for r in rows] == ["missing", "timeout", "failed"]
    assert all(r["hit"] is False and r["error"] for r in rows)
    assert rows[2]["poses"][0]["unknown"] == ["internal_energy"]


@pytest.mark.parametrize("case", ["wrong job", "grid", "ligand", "YAML", "SDF", "returncode",
                                  "unknown below rank one", "unknown PB RMSD", "missing SDF"])
def test_bad_trial_cannot_win_or_hide_other_results(pilot, case):
    result = research.read(pilot.first)
    sdf = pilot.first.parent / "out/a.sdf"
    if case == "wrong job":
        result["job"] = "c"*64
    if case in ("grid", "ligand"):
        result["request"]["inputs"]["grid.json" if case == "grid" else "ligand.dms"] = "d"*64
    if case == "YAML":
        pilot.first.with_name("input.yaml").write_text("changed")
    if case == "SDF":
        sdf.write_text(SDF)
    if case == "missing SDF":
        sdf.unlink()
    if case == "returncode":
        result["returncode"] = 1
    if case == "unknown below rank one":
        pilot.flags["1S19", 0] = {"internal_energy": None}
    if case == "unknown PB RMSD":
        pilot.flags["1S19", 1] = {physical.PB_RMSD: None}
    run.save(result, pilot.first)
    rows = evaluate(pilot, code=1)["rows"]
    assert [r["status"] for r in rows] == ["failed", "ok", "ok"]
    assert rows[0]["hit"] is False and rows[0]["error"]
    assert rows[1]["hit"] is True


@pytest.mark.parametrize("elapsed", [None, -1, True, 1.5])
def test_invalid_elapsed_record_stays_in_the_denominator(pilot, elapsed):
    result = research.read(pilot.first)
    if elapsed is None:
        del result["elapsed_ns"]
    else:
        result["elapsed_ns"] = elapsed
    run.save(result, pilot.first)
    rows = evaluate(pilot, code=1)["rows"]
    assert [row["status"] for row in rows] == ["failed", "ok", "ok"]
    assert "elapsed_ns" in rows[0]["error"] and rows[0]["hit"] is False
    assert rows[0]["result_sha256"] == run.digest(pilot.first)


@pytest.mark.parametrize("case", ["plan", "endpoint", "dataset", "archive", "seed", "unplanned",
                                  "wrong group", "partial job", "development", "launcher", "runner"])
def test_reject_misattributed_study(pilot, case):
    plan = research.read(pilot.plan)
    job = pilot.runs / "job.json"
    header = research.read(job)
    if case == "endpoint":
        plan["endpoint"] = "any rank"
    if case == "dataset":
        pilot.manifest.write_text("{}")
    if case == "archive":
        pilot.archive.write_bytes(b"changed")
    if case == "seed":
        header["seeds"] = [7.0]
    if case == "unplanned":
        (pilot.runs / "extra").mkdir()
        run.save({}, pilot.runs / "extra/result.json")
    if case == "wrong group":
        header["groups"] = ["PoseBuster"]
    if case == "partial job":
        header["systems"].pop()
    if case in ("development", "launcher"):
        header["release"] = dict(build="rustc-development" if case == "development" else "rattle",
                                 cli=header["binary"] if case == "development" else "b"*64,
                                 manifest="f"*64, engine="e"*64)
    if case == "runner":
        header["runner"] = "b"*64
    run.save(plan, pilot.plan)
    run.save(header, job)
    with pytest.raises(ValueError):
        evaluate(pilot, digest="0"*64 if case == "plan" else None)
    assert not (pilot.dest / "report.json").exists()


def test_manifest_written_after_input_is_a_failed_binding(pilot):
    os.utime(pilot.first.with_name("input.yaml"), (1, 1))
    rows = evaluate(pilot, code=1)["rows"]
    assert [r["status"] for r in rows] == ["failed", "ok", "ok"]
    assert "late" in rows[0]["error"]


@pytest.mark.parametrize("root", ["relative", "/tmp/../other", "/another/absolute"])
def test_require_one_absolute_input_tree(pilot, root):
    result = research.read(pilot.first)
    paths = result["request"]["config"]["Inputs"]
    for field in paths:
        paths[field] = f"{root}/Astex/1S19/" + Path(paths[field]).name
    pilot.first.with_name("input.yaml").write_text(yaml.safe_dump(result["request"]["config"]))
    run.save(result, pilot.first)
    if root == "/another/absolute":
        with pytest.raises(ValueError, match="mixed input roots"):
            evaluate(pilot)
    else:
        assert evaluate(pilot, code=1)["rows"][0]["status"] == "failed"


def test_later_pose_cannot_replace_an_earlier_measurement(pilot, monkeypatch):
    original = Checks.bust

    def change_previous(self, output, crystal, rec):
        if rec.read_text() == "2BSM":
            pilot.first.write_text("{}")
        return original(self, output, crystal, rec)

    monkeypatch.setattr(Checks, "bust", change_previous)
    with pytest.raises(ValueError, match="changed"):
        evaluate(pilot)
    assert not (pilot.dest / "report.json").exists()


@pytest.mark.parametrize("case", ["duplicate key", "inputs list", "invented timeout"])
def test_keep_digest_even_when_a_trial_cannot_be_parsed(pilot, case):
    record = research.read(pilot.first)
    if case == "duplicate key":
        pilot.first.write_text('{"job":"a", "job":"b"}')
    elif case == "inputs list":
        record["request"]["inputs"] = []
        run.save(record, pilot.first)
    else:
        run.save(dict(job=record["job"], request=record["request"], elapsed_ns=1,
                      error="other step timed out after 10 seconds"), pilot.first)
    first = evaluate(pilot, code=1)["rows"][0]
    assert first["status"] == "failed" and first["hit"] is False
    assert first["result_sha256"] == run.digest(pilot.first)
