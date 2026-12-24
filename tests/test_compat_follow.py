"""Boolean scalar controls for the CPU YAML entry point at upstream bd2c5a8."""
from io import StringIO
from itertools import product
from pathlib import Path

import pytest
import yaml

from ud2 import cli
from ud2.dms import Atom, Molecule
from ud2.protocol import write_batch


@pytest.fixture
def dispatch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg) or [])

    def parse(settings="", advanced="", *, invalid=False):
        Path("input.yaml").write_text(f"""Inputs: {{ligand_dms_full: lig, receptor_dms_full: rec}}
Outputs: {{dir: poses}}
Settings:
  task: screen
  search_mode: free
  center_x: 0
  center_y: 0
  center_z: 0
  size_x: 30
  size_y: 30
  size_z: 30
  {settings}
Advanced:
  seed: 9996
  {advanced}
""")
        code = cli.main(["input.yaml"])
        if invalid:
            assert code == 2 and calls == []
            return
        assert code == 0 and len(calls) == 1
        return calls.pop()

    return parse


@pytest.mark.parametrize("randomize,fixed,flags", [
    ("Y", "N", "1 0"), ("n", "N", "0 0"), ("Y", "y", "0 1"),
])
def test_single_letters_reach_search_header_and_respect_constraints(dispatch, randomize, fixed, flags):
    cfg = dispatch(f"constraint_docking: {fixed}", f"randomize: {randomize}")
    packet = StringIO()
    cfg.header(packet, [], [], 1)
    assert packet.getvalue().split()[7:9] == flags.split()


@pytest.mark.parametrize("token,expected", [
    ("y", True), ("N", False), ("'n'", False), ("!!bool y", True), ("!!int N", False),
    ("yes", True), ("YES", True), ("No", False), ("On", True), ("off", False),
    ("TRUE", True), ("False", False),
])
def test_direction_and_decomposition_flags(dispatch, token, expected):
    cfg = dispatch(f"angular_hbond: &flag {token}\n  decomp: *flag", "tor_lib: *flag")
    assert cfg.angular is cfg.decomp is cfg.use_ranges is expected
    packet = StringIO()
    atom = Molecule(0, 0, 1, "test", atoms=[Atom(6, (0., 0., 0.), 0., 2)])
    write_batch(packet, cfg.grid, atom, [atom], cfg.angular)
    assert packet.getvalue().splitlines()[0].split()[-1] == str(int(expected))


@pytest.mark.parametrize("token", ["0", "1", "'1'", "tRuE", "oN", "nO", "YEs", "' y '",
                                   "null", "[]", "{}", "!custom y", "!!python/name:os.system ''"])
def test_invalid_direction_flag_never_launches(dispatch, token):
    dispatch(f"angular_hbond: {token}", invalid=True)


@pytest.mark.parametrize("settings,advanced", [
    ("constraint_docking: 1", ""), ("decomp: fALSe", ""), ("", "tor_lib: oFF"),
    ("", "randomize: 0"), ("", "use_grid: yES"), ("", "use_grid: 1"),
])
def test_no_numeric_or_mixed_case_switches(dispatch, settings, advanced):
    dispatch(settings, advanced, invalid=True)


def test_scalar_alias_keeps_path_spelling_and_yaml_defaults():
    text = """Outputs: {dir: &switch N}
Advanced: {randomize: *switch, tor_lib: *switch, use_grid: *switch}
Settings: {angular_hbond: *switch}
"""
    parsed = yaml.load(text, Loader=cli._ConfigLoader)
    assert parsed["Outputs"]["dir"] == "N"
    assert all(v is False for v in parsed["Advanced"].values())
    assert parsed["Settings"]["angular_hbond"] is False
    assert yaml.safe_load(text)["Settings"]["angular_hbond"] == "N"


def test_all_ascii_case_permutations_of_the_eight_cpu_words():
    fields = {
        "Settings": ("angular_hbond", "constraint_docking", "decomp"),
        "Advanced": ("randomize", "tor_lib", "use_grid"),
    }
    for expected, words in ((True, ("y", "yes", "true", "on")), (False, ("n", "no", "false", "off"))):
        for name in words:
            for letters in product(*zip(name, name.upper())):
                token = "".join(letters)
                for section, keys in fields.items():
                    for key in keys:
                        text = f"{section}: {{{key}: {token}}}"
                        if token.islower() or token.isupper() or token.istitle():
                            assert yaml.load(text, Loader=cli._ConfigLoader)[section][key] is expected
                        else:
                            with pytest.raises(ValueError):
                                yaml.load(text, Loader=cli._ConfigLoader)
