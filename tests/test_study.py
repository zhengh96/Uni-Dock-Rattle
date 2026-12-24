"""Failure cases for the CPU study runner and redocking reader."""

from argparse import Namespace
import json

import pytest
from rdkit import Chem
import yaml

from bench import run
from bench.redock import evaluate_system, graph
from bench.screen import read_scores


def make_request(work):
    root = work / "inputs"
    root.mkdir()
    grid = dict(center_x=0., center_y=0., center_z=0., size_x=25., size_y=25., size_z=25.)
    (root / "grid.json").write_text(json.dumps(grid))
    spec = dict(grid=grid, ligand="L", receptor="R", molecules=["propane"])
    inputs = {"ligand.dms": "L", "receptor.dms": "R", "grid.json": run.digest(root / "grid.json")}
    request = dict(config=run.config(root, 7), inputs=inputs)
    (work / "input.yaml").write_text(yaml.safe_dump(request["config"]))
    mol = Chem.MolFromSmiles("CCC")
    conf = Chem.Conformer(3)
    for i in range(3):
        conf.SetAtomPosition(i, (i, float(i == 1), 0.))
    mol.AddConformer(conf)
    for k, v in dict(_Name="propane", ud2_molecule_name="propane", ud2_pose_index="0",
                     vina_pose_score="-1", vina_affinity_score="-1").items():
        mol.SetProp(k, v)
    (work / "out").mkdir()
    with Chem.SDWriter(str(work / "out" / "poses.sdf")) as writer:
        writer.write(mol)
    result = dict(run.collect(work), request=request, returncode=0)
    run.save(result, work / "result.json")
    return spec, mol, result


def make_screen_request(tmp_path):
    spec, mol, result = make_request(tmp_path)
    source = tmp_path / "inputs"
    for key in ("ligand", "receptor"):
        path = source / (key + ".dms")
        path.write_bytes(key.encode())
        spec[key] = result["request"]["inputs"][path.name] = run.digest(path)
    spec["molecules"] = {"propane": {"label": 1}}
    run.save(result, tmp_path / "result.json")
    return spec, mol, result


@pytest.mark.parametrize("count", [1, 10, 11])
def test_screen_pose_limit_applies_per_ligand_across_files(tmp_path, count):
    spec, mol, result = make_screen_request(tmp_path)
    assert result["request"]["config"]["Advanced"]["num_pose"] == 10
    spec["molecules"]["other"] = {"label": 0}
    expected = {name: graph(mol) for name in spec["molecules"]}
    path = tmp_path / "out" / "more.sdf"
    with Chem.SDWriter(str(path)) as writer:
        for rank in range(1, count):
            mol.SetProp("ud2_pose_index", str(rank))
            writer.write(mol)
        mol.SetProp("_Name", "other")
        mol.SetProp("ud2_molecule_name", "other")
        mol.SetProp("ud2_pose_index", "0")
        writer.write(mol)
    result["outputs"]["out/more.sdf"] = run.digest(path)
    result.update(ligands=2, records=count + 1)
    run.save(result, tmp_path / "result.json")
    if count == 11:
        with pytest.raises(ValueError, match="pose count"):
            read_scores(tmp_path, spec, expected, 7)
    else:
        rows = read_scores(tmp_path, spec, expected, 7)
        assert {k: row["poses"] for k, row in rows.items()} == {"propane": count, "other": 1}


@pytest.mark.parametrize("field,value", [
    ("_Name", "wrong ligand"), ("ud2_pose_index", "0"), ("ud2_pose_index", "2"),
    ("vina_affinity_score", "nan"), ("vina_pose_score", "-inf"),
])
def test_second_file_must_preserve_ligand_identity_contiguous_ranks_and_scores(tmp_path, field, value):
    spec, mol, result = make_screen_request(tmp_path)
    mol.SetProp("ud2_pose_index", "1")
    mol.SetProp(field, value)
    path = tmp_path / "out" / "second.sdf"
    with Chem.SDWriter(str(path)) as writer:
        writer.write(mol)
    result["outputs"]["out/second.sdf"] = run.digest(path)
    result["records"] = 2
    run.save(result, tmp_path / "result.json")
    with pytest.raises(ValueError):
        read_scores(tmp_path, spec, {"propane": graph(mol)}, 7)


def test_screen_rejects_missing_ligand_even_when_result_counts_match_output(tmp_path):
    spec, mol, _ = make_screen_request(tmp_path)
    spec["molecules"]["absent"] = {"label": 0}
    expected = {name: graph(mol) for name in spec["molecules"]}
    with pytest.raises(ValueError):
        read_scores(tmp_path, spec, expected, 7)


def test_cross_score_can_collect_a_union_larger_than_a_screening_arm(tmp_path):
    from bench.cross_score import read

    _, mol, _ = make_screen_request(tmp_path)
    mol.SetProp("vina_box_penalty", "0")
    with Chem.SDWriter(str(tmp_path / "out" / "poses.sdf")) as writer:
        for rank in range(11):
            mol.SetProp("ud2_pose_index", str(rank))
            writer.write(mol)
    assert len(read(tmp_path, run.collect(tmp_path))) == 11


@pytest.mark.parametrize("field", ["records", "ligands"])
@pytest.mark.parametrize("value", [True, 1.0])
def test_screen_output_counts_must_be_integers(tmp_path, field, value):
    spec, mol, result = make_screen_request(tmp_path)
    result[field] = value
    run.save(result, tmp_path / "result.json")
    with pytest.raises(ValueError):
        read_scores(tmp_path, spec, {"propane": graph(mol)}, 7)


@pytest.mark.parametrize("name", ["ligand.dms", "receptor.dms", "grid.json"])
def test_screen_relocation_verifies_input_bytes_and_keeps_original_request(tmp_path, name):
    spec, mol, _ = make_screen_request(tmp_path)
    source = tmp_path / "inputs"
    expected = {"propane": graph(mol)}
    original = read_scores(tmp_path, spec, expected, 7)
    copy = source.rename(tmp_path / "relocated")
    with pytest.raises(FileNotFoundError):
        read_scores(tmp_path, spec, expected, 7)
    assert read_scores(tmp_path, spec, expected, 7, inputs=copy) == original
    with pytest.raises(ValueError, match="protocol"):
        read_scores(tmp_path, spec, expected, 8, inputs=copy)
    path = copy / name
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="input digest"):
        read_scores(tmp_path, spec, expected, 7, inputs=copy)


@pytest.mark.parametrize("field,value", [("seed", 8), ("refine_steps", 0), ("num_pose", 1)])
def test_rejects_drift_with_matching_grid_and_pose(tmp_path, field, value):
    spec, mol, result = make_request(tmp_path)
    result["request"]["config"]["Advanced"][field] = value
    run.save(result, tmp_path / "result.json")
    with pytest.raises(ValueError, match="protocol"):
        evaluate_system(tmp_path, spec, mol, mol, seed=7)


def test_declared_seed_and_files_are_independent_evidence(tmp_path):
    spec, mol, result = make_request(tmp_path)
    (pose,) = evaluate_system(tmp_path, spec, mol, mol, seed=7)
    assert pose == dict(rmsd=0., pose_score=-1., affinity=-1.)
    with pytest.raises(ValueError, match="protocol"):
        evaluate_system(tmp_path, spec, mol, mol, seed=8)
    (tmp_path / "input.yaml").write_text("Settings: {}\n")
    with pytest.raises(ValueError, match="YAML"):
        evaluate_system(tmp_path, spec, mol, mol, seed=7)
    (tmp_path / "out" / "extra.sdf").touch()
    with pytest.raises(ValueError, match="unrecorded"):
        run.verify_result(tmp_path, result)


def test_numeric_engine_change_under_the_same_launcher(tmp_path, monkeypatch):
    # The launcher never executes. An empty job body isolates startup validation.
    root = tmp_path / "release"
    for name in ("bin/ud2", "libexec/dock", "ud2/runner.py"):
        path = root / name
        path.parent.mkdir(parents=True)
        path.write_text("#!/bin/false\n")
    files = {str(p.relative_to(root)): run.digest(p) for p in root.rglob("*") if p.is_file()}
    run.save(dict(build="rattle", sha256=files), root / "manifest.json")
    (root / "libexec/dock").write_text("different binary")
    inputs = tmp_path / "inputs" / "Astex" / "one"
    inputs.mkdir(parents=True)
    for name in ("grid.json", "ligand.dms", "receptor.dms"):
        (inputs / name).write_text("{}")
    args = Namespace(binary=root / "bin/ud2", inputs=inputs.parents[1], groups=["Astex"],
                     seeds=[7], timeout=60, dest=tmp_path / "dest")
    monkeypatch.setattr(run.os, "sched_getaffinity", lambda _: {0}, raising=False)
    monkeypatch.setattr(run, "execute", lambda *_: dict(ligands=1, records=1))
    with pytest.raises(ValueError, match="modified release"):
        run.run(args)
    assert not args.dest.exists()


@pytest.mark.parametrize("foreign", ["b" * 64, None, False])
def test_screen_reader_cannot_attribute_a_tagged_result_without_its_job(tmp_path, foreign):
    spec, mol, result = make_screen_request(tmp_path)
    run.save(dict(result, job=foreign), tmp_path / "result.json")
    with pytest.raises(ValueError, match="job"):
        read_scores(tmp_path, spec, {"propane": graph(mol)}, 7)


def test_screen_rejects_missing_or_substituted_job_before_ranking(tmp_path):
    spec, mol, result = make_screen_request(tmp_path)
    expected = {"propane": graph(mol)}
    original = read_scores(tmp_path, spec, expected, 7)
    pin = "a" * 64
    with pytest.raises(ValueError, match="job"):
        read_scores(tmp_path, spec, expected, 7, job_digest=pin)
    run.save(dict(result, job=pin), tmp_path / "result.json")
    assert read_scores(tmp_path, spec, expected, 7, job_digest=pin) == original
    for wrong in ("b" * 64, "", True):
        with pytest.raises(ValueError, match="job"):
            read_scores(tmp_path, spec, expected, 7, job_digest=wrong)


@pytest.mark.parametrize("changes", [
    dict(groups=[]), dict(binary=None), dict(systems=["sigma2"]),
    dict(groups=["D4", "D4"]), dict(systems=[]), dict(seeds=[False]),
])
def test_screen_evaluation_requires_a_real_batch_covering_its_systems(tmp_path, changes):
    from bench import screen

    job = dict(groups=["D4"], seeds=[7], systems=["D4"], binary="b" * 64, runner="c" * 64)
    run.save({**job, **changes}, tmp_path / "job.json")
    manifest = tmp_path / "manifest.json"
    run.save(dict(archive=screen.SHA, errors={}, systems={"D4": {}, "sigma2": {}}), manifest)
    args = Namespace(runs=tmp_path, manifest=manifest, groups=None, seeds=None,
                     archive=None, legacy_job_sha256=None, out=tmp_path / "screen.json")
    with pytest.raises(ValueError, match="group|binary|system|seed"):
        screen.evaluate(args)
    assert not args.out.exists()


def test_legacy_evaluation_must_name_the_original_job(tmp_path):
    from bench import screen

    run.save(dict(groups=["D4"], systems=["D4"], seeds=[7]), tmp_path / "job.json")
    with pytest.raises(ValueError, match="legacy job digest mismatch"):
        screen.evaluate(Namespace(runs=tmp_path, legacy_job_sha256="a" * 64))


@pytest.mark.parametrize("change", [dict(engine=None), dict(protocol=False), dict(release={})])
def test_screen_rejects_incomplete_diagnostic_identity_before_reading_scores(tmp_path, change):
    from bench import screen

    job = dict(binary="1"*64, engine="2"*64, protocol="3"*64, kind="cold-verdict-diagnostic",
               release=False, seeds=[7], systems=["D4"], groups=["D4"], source="4"*40)
    run.save({**job, **change}, tmp_path / "job.json")
    manifest = tmp_path / "manifest.json"
    run.save(dict(archive=screen.SHA, errors={}, systems={"D4": {}}), manifest)
    with pytest.raises(ValueError, match="diagnostic"):
        screen.evaluate(Namespace(runs=tmp_path, manifest=manifest, groups=None, seeds=None,
                                  archive=None, legacy_job_sha256=None))
