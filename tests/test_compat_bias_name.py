"""Read bias names as CPU strings even when YAML would infer a boolean."""
from pathlib import Path

import pytest

from ud2 import cli


SPELLINGS = [
    ("no", "no"), ("'no'", "no"), ("pos", "pos"), ("align", "align"),
    ("!!bool pos", "pos"), ("!!int align", "align"),
    ("off", None), ("Off", None), ("OFF", None), ("false", None),
    ("False", None), ("FALSE", None), ("No", None), ("NO", None),
    ("'off'", None), ("'false'", None), ("~", None),
]


def document(alias=None, kind=None, *, stop="0"):
    settings = "" if alias is None else f", bias: {alias}"
    block = "" if kind is None else f"bias: {{type: {kind}}}"
    return f"""Hardware: {{ncpu: 1}}
Inputs: {{ligand_dms_full: missing, receptor_dms_full: missing}}
Outputs: {{dir: poses}}
Settings: {{center_x: 0, center_y: 0, center_z: 0, size_x: 10, size_y: 10, size_z: 10}}
Advanced: {{ff_minimize_steps: {stop}{settings}}}
{block}
"""


CASES = [(token, None, expected) for token, expected in SPELLINGS]
CASES += [("align", token, expected) for token, expected in SPELLINGS]
CASES += [("off", "pos", "pos"), ("[]", "pos", None), (None, None, "no")]


@pytest.mark.parametrize("alias,kind,expected", CASES)
def test_configured_bias_reaches_dispatcher_only_for_cpu_names(tmp_path, monkeypatch, alias, kind, expected):
    monkeypatch.chdir(tmp_path)
    Path("case.yml").write_text(document(alias, kind))
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg.bias) or [])
    status = cli.main(["case.yml"])
    assert (status, calls) == ((2, []) if expected is None else (0, [expected]))


def test_shared_no_is_still_a_boolean_for_randomization(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    text = document(kind="*v").replace("Advanced: {", "Advanced: {randomize: &v no, ")
    Path("case.yml").write_text(text)
    calls = []
    monkeypatch.setattr(cli, "execute", lambda cfg, binary: calls.append(cfg) or [])
    assert cli.main(["case.yml"]) == 0
    assert calls[0].bias == "no" and calls[0].randomize is False
