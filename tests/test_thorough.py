"""The YAML-only thorough preset changes exactly two search limits."""
from copy import deepcopy

import pytest

from ud2 import cli, config
from unidock_engine.api.python.pipeline import run_docking_pipeline as legacy_pipeline
from unidock_rattle.api.python.pipeline import run_docking_pipeline


def test_help_describes_the_opt_in_preset(capsys):
    with pytest.raises(SystemExit) as result:
        cli.main(["--help"])
    assert result.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert "search_mode: thorough" in help_text
    assert "69 chains" in help_text and "20 Monte Carlo steps" in help_text


@pytest.mark.parametrize("task", ["screen", "mc", "optimize", "randomize", "score"])
def test_thorough_matches_free_before_and_after_task_rules(task):
    options = cli.example_config()
    options["Settings"].update(task=task, search_mode="thorough", constraint_docking=True)
    options["Advanced"].update(seed=77123, opt_steps=7, refine_steps=9)
    before = deepcopy(options)
    expected = deepcopy(options)
    expected["Settings"]["search_mode"] = "free"
    expected["Advanced"].update(exhaustiveness=69, mc_steps=20)
    assert cli.resolve(options) == config.resolve(expected)
    assert options == before


def test_omitted_mode_and_python_api_keep_their_policies():
    assert legacy_pipeline is run_docking_pipeline
    options = cli.example_config()
    del options["Settings"]["search_mode"]
    cfg = cli.resolve(options)
    assert (cfg.chains, cfg.steps, cfg.local) == (128, 30, -1)
    options["Settings"]["search_mode"] = "thorough"
    with pytest.raises(ValueError, match="unsupported search mode thorough"):
        cli.resolve(options, api=True)
    with pytest.raises(ValueError, match="unsupported search mode thorough"):
        run_docking_pipeline("l", "r", "out", 0, 0, 0, 20, 20, 20, search_mode="thorough")


def test_only_the_exact_preset_is_accepted_without_advanced_options():
    options = cli.example_config()
    del options["Advanced"]
    options["Settings"]["search_mode"] = "thorough"
    cfg = cli.resolve(options)
    assert (cfg.chains, cfg.steps, cfg.local, cfg.refine) == (69, 20, -1, 5)
    options["Settings"]["search_mode"] = "Thorough"
    with pytest.raises(ValueError, match="unsupported search mode Thorough"):
        cli.resolve(options)


@pytest.mark.parametrize("field, value", [("exhaustiveness", 0), ("mc_steps", -1)])
def test_thorough_rejects_invalid_limits_before_overriding(field, value):
    options = cli.example_config()
    options["Settings"]["search_mode"] = "thorough"
    options["Advanced"][field] = value
    with pytest.raises(ValueError, match=field):
        cli.resolve(options)
