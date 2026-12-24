"""Exercise the YAML dispatcher through request selection, without a numerical process."""
import io
from pathlib import Path
import sqlite3

import pytest
import yaml

from ud2 import cli
from ud2.dms import Molecule, selected_poses


@pytest.fixture
def dispatch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg) or [])

    def run(inputs="", *, output="poses", ligand="ligand.dms", receptor="receptor.dms",
            extra="", success=True):
        config = Path("config.yaml")
        config.write_text(f"""\
Inputs:
  ligand_dms_full: {ligand}
  receptor_dms_full: {receptor}
{inputs}
Outputs: {{dir: {output}}}
Settings:
  task: score
  center_x: 0
  center_y: 0
  center_z: 0
  size_x: 10
  size_y: 10
  size_z: 10
Advanced:
  num_pose: 2
  tor_lib: false
{extra}
""")
        code = cli.main([str(config)])
        if not success:
            assert code != 0 and not calls
            return
        assert code == 0
        assert len(calls) == 1
        return calls.pop()

    return run


def test_plain_selection_name_does_not_silently_discard_poses(dispatch):
    with sqlite3.connect("off") as db:
        db.execute("CREATE TABLE selected_poses(name TEXT, rank INTEGER, xyz TEXT)")
        db.executemany("INSERT INTO selected_poses VALUES ('probe', ?, ?)",
                       [(1, "0 0 0"), (0, "1 0 0")])
    cfg = dispatch("  selected_poses: off")
    assert cfg == dispatch("  selected_poses: 'off'")
    assert cfg.selected == Path("off") and cfg.count == cfg.chains == 2
    ligand = Molecule(0, 0, 1, "probe")
    assert selected_poses(cfg.selected, ligand, cfg.count) == [[(1, 0, 0)], [(0, 0, 0)]]
    packet = io.StringIO()
    cfg.header(packet, [0], [ligand], 0)
    assert packet.getvalue().startswith("SELECTED3 ")


@pytest.mark.parametrize("scalar", ["0", "YES", "false", "010", "2026-02-28", "2026-02-31", "3.0"])
def test_plain_file_components_preserve_spelling(dispatch, scalar):
    cfg = dispatch(f"  selected_poses: {scalar}", output=scalar,
                   extra=f"  ligand_dms: {scalar}\n  protein_dms: {scalar}")
    assert cfg.selected == cfg.output == Path(scalar)
    assert cfg.ff_files == (Path(scalar), Path(scalar))
    assert cfg.use_ranges is False


def test_alias_does_not_retag_other_fields(dispatch):
    cfg = dispatch("  selected_poses: off", ligand="&value 010", receptor="yes",
                   extra="  seed: *value")
    assert (cfg.ligand, cfg.receptor, cfg.seed) == (Path("010"), Path("yes"), 8)
    assert cfg.selected == Path("off")
    assert yaml.safe_load("off") is False


def test_yaml_cpp_uses_first_direct_key(dispatch):
    direct = dispatch()
    merged = "  <<: {selected_poses: off}"
    assert dispatch(merged) == direct
    assert dispatch(merged + "\n  selected_poses: null").selected == Path("null")
    assert dispatch("  selected_poses: off\n  selected_poses: ''").selected == Path("off")
    assert dispatch("  selected_poses: ''\n  selected_poses: off") == direct
    # PyYAML users outside the CLI retain their existing merge behavior.
    assert yaml.safe_load("<<: {selected_poses: off}") == {"selected_poses": False}


@pytest.mark.parametrize("tag", ["!!merge", "!!null", "!!str"])
def test_explicit_tag_cannot_hide_a_direct_selection_key(dispatch, tag):
    assert dispatch(f"  {tag} selected_poses: off").selected == Path("off")


def test_no_inherited_sections_or_paths(dispatch):
    cfg = dispatch(extra="  <<: {ligand_dms: off, protein_dms: off}")
    assert cfg.ff_files == (cfg.ligand, cfg.receptor)
    assert dispatch(extra="\n<<: {Inputs: {selected_poses: off}}") == cfg
    assert dispatch(extra="\nInputs: {selected_poses: off}") == cfg
    with pytest.raises(KeyError):
        yaml.load("<<: {Inputs: {selected_poses: off}}", Loader=cli._ConfigLoader)["Inputs"]


@pytest.mark.parametrize("value", ["!!null ~", "! ~", "!!str ~", "'~'"])
def test_explicit_scalar_keeps_literal_value_in_all_six_paths(dispatch, value):
    cfg = dispatch("  selected_poses: *file", ligand=f"&file {value}", receptor="*file",
                   output="*file", extra="  ligand_dms: *file\n  protein_dms: *file")
    assert cfg.ligand == cfg.receptor == cfg.selected == cfg.output == Path("~")
    assert cfg.ff_files == (Path("~"), Path("~"))


@pytest.mark.parametrize("value", ["!!null ''", "!!null", "! ''"])
def test_explicit_empty_scalar_keeps_direct_score(dispatch, value):
    assert dispatch(f"  selected_poses: {value}") == dispatch()


@pytest.mark.parametrize("name", ["<<", "="])
def test_plain_punctuation_is_a_filename_in_value_position(dispatch, name):
    assert dispatch(f"  selected_poses: {name}").selected == Path(name)


@pytest.mark.parametrize("value", ["null", "NULL", "~", ""])
def test_yaml_cpp_null_filename(dispatch, value):
    assert dispatch(f"  selected_poses: {value}").selected == Path("null")


def test_missing_and_quoted_empty_leave_direct_scoring(dispatch):
    direct = dispatch()
    assert dispatch("  selected_poses: ''") == direct
    assert direct.selected is None and direct.count == 1


@pytest.mark.parametrize("value", ["[]", "{}", "!custom off", "!!python/name:os.remove ''"])
def test_invalid_path_does_not_fall_back_to_direct_scoring(dispatch, value):
    dispatch(f"  selected_poses: {value}", success=False)
