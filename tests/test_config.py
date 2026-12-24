from inspect import signature
import io

import pytest
import yaml

from ud2.config import resolve
from ud2.output import records
from unidock_rattle.api.python.pipeline import run_docking_pipeline


def settings(task="screen", mode="fast", **advanced):
    return dict(Inputs=dict(ligand_dms_full="x", receptor_dms_full="y"), Outputs=dict(dir="out"),
                Settings=dict(center_x=0, center_y=0, center_z=0, size_x=20, size_y=20, size_z=20,
                              search_mode=mode, task=task), Advanced=advanced)


def test_cpu_limit_respects_both_online_and_affinity(monkeypatch):
    monkeypatch.setattr("os.cpu_count", lambda: 3)
    monkeypatch.setattr("os.sched_getaffinity", lambda _: set(range(180)), raising=False)
    assert resolve(settings()).ncpu == 3
    assert resolve(settings() | {"Hardware": {"ncpu": 2}}).ncpu == 2
    monkeypatch.setattr("os.sched_getaffinity", lambda _: {2}, raising=False)
    assert resolve(settings() | {"Hardware": {"ncpu": 8}}).ncpu == 1


def test_different_entrypoint_presets_and_constraints():
    d = settings()
    d["Settings"]["constraint_docking"] = True
    cli = resolve(d)
    api = resolve(d, api=True)
    assert (cli.chains, cli.steps, cli.local, cli.randomize) == (64,20,-1,False)
    assert (api.chains, api.steps, api.local, api.randomize) == (64,30,3,True)
    params = list(signature(run_docking_pipeline).parameters.values())
    assert params[10].default == "balance"
    assert params[-1].name == "selected_poses"
    assert params[17].name == "rescore_pool"


def test_task_overrides():
    cfg = resolve(settings("randomize", "free", exhaustiveness=4, mc_steps=32))
    assert (cfg.count, cfg.steps, cfg.refine, cfg.rmsd) == (4,0,0,0)
    cfg = resolve(settings("optimize", refine_steps=8))
    assert (cfg.count, cfg.steps, cfg.refine, cfg.randomize) == (1,0,8,False)
    cfg = resolve(settings("score", randomize=True))
    assert not cfg.randomize and cfg.count == cfg.chains == 1
    d = settings("score", num_pose=5)
    d["Inputs"]["selected_poses"] = "poses.db"
    assert resolve(d).chains == 5
    d["Settings"]["task"] = "screen"
    with pytest.raises(ValueError):
        resolve(d)


def test_empty_selection_requires_an_explicit_zero_count():
    d = settings("score")
    header = "poses 0 0\n"
    with pytest.raises(ValueError, match="invalid pose count"):
        list(records(io.StringIO(header), resolve(d), [None], None))
    d["Inputs"]["selected_poses"] = "selections.sqlite"
    cfg = resolve(d)
    assert list(records(io.StringIO(header), cfg, [None], None, [0])) == []
    with pytest.raises(ValueError, match="wrong selected"):
        list(records(io.StringIO(header), cfg, [None], None, [1]))
    with pytest.raises(ValueError, match="missing or misordered"):
        list(records(io.StringIO(""), cfg, [None], None, [0]))


def test_bias_block_overrides_alias():
    d = settings(bias="pos", bias_k=4)
    d["bias"] = yaml.safe_load("type: no\nk: 0.4\nring: {k: 15}")
    cfg = resolve(d)
    assert (cfg.bias, cfg.bias_k, cfg.ring) == ("no",0.4,(15.0,3.0,1.0))


@pytest.mark.parametrize("advanced", [dict(rng_period=1), dict(num_pose=0),
                                       dict(ff_minimize_mode=1), dict(rmsd_limit=float("nan"))])
def test_invalid_settings_fail_before_execution(advanced):
    with pytest.raises(ValueError):
        resolve(settings(**advanced))
