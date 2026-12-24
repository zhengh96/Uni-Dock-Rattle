"""Keep empty output paths distinct from an explicit current-directory request."""
from pathlib import Path

import pytest

from ud2 import cli
from unidock_rattle.api.python import pipeline


@pytest.fixture
def dispatch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg) or [])

    def run(token):
        Path("job.yaml").write_text(f"""Inputs:
  ligand_dms_full: ligand.dms
  receptor_dms_full: protein.dms
  selected_poses: ''
Outputs: {{dir: {token}}}
Settings:
  task: score
  center_x: 0
  center_y: 0
  center_z: 0
  size_x: 10
  size_y: 10
  size_z: 10
""")
        return cli.main(["job.yaml"]), calls

    return run


@pytest.mark.parametrize("token", ["''", '""', "!!str ''", "!!null ''"])
def test_explicitly_empty_dir_never_dispatches(dispatch, token, capsys):
    status, calls = dispatch(token)
    assert status == 2 and not calls
    assert "Outputs.dir" in capsys.readouterr().err


@pytest.mark.parametrize("token, expected", [
    (".", "."), ("poses", "poses"), ("'  '", "  "), ("null", "null"), ("", "null"),
])
def test_nonempty_path_is_literal_and_optional_selection_stays_empty(dispatch, token, expected):
    status, calls = dispatch(token)
    assert status == 0 and len(calls) == 1
    assert calls[0].output == Path(expected) and calls[0].selected is None


def test_python_output_dir_distinguishes_empty_from_dot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(pipeline, "execute", calls.append)

    def submit(output):
        pipeline.run_docking_pipeline("ligand.dms", "protein.dms", output,
                                      0, 0, 0, 10, 10, 10, task="score")

    with pytest.raises(ValueError, match="Outputs.dir"):
        submit("")
    assert not calls
    submit(".")
    submit(Path("."))
    assert [cfg.output for cfg in calls] == [Path("."), Path(".")]


@pytest.mark.parametrize("name", ["", ".", "poses"])
def test_python_path_protocol_is_checked_and_used_once(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(pipeline, "execute", calls.append)

    class Output:
        reads = 0

        def __fspath__(self):
            self.reads += 1
            return name

    output = Output()

    def submit():
        pipeline.run_docking_pipeline("ligand.dms", "protein.dms", output,
                                      0, 0, 0, 10, 10, 10, task="score")

    if name:
        submit()
        assert [cfg.output for cfg in calls] == [Path(name)]
    else:
        with pytest.raises(ValueError, match="Outputs.dir"):
            submit()
        assert not calls
    assert output.reads == 1
