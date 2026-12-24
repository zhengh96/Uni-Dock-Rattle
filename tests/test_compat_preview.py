"""CPU YAML to the DOCK3 clustering mask, without launching a numerical worker."""

from io import StringIO
from types import SimpleNamespace

import pytest
import yaml

from ud2 import cli


BASE = """Inputs: {ligand_dms_full: &atom '010', receptor_dms_full: receptor.dms}
Outputs: {dir: out}
Settings: {search_mode: free, center_x: *atom, center_y: 0, center_z: 0, size_x: 10, size_y: 10, size_z: 10}
"""


def packet(raw):
    cfg = cli.resolve(yaml.load(BASE + raw, Loader=cli._ConfigLoader))
    assert str(cfg.ligand) == "010" and cfg.grid["center_x"] == 10
    out = StringIO()
    # A batch can select ligands out of the order of the input DMS file.
    order = [2, 0, 1, 3]
    cfg.header(out, order, [SimpleNamespace(size=16, name=f"lig{i}") for i in order], 1)
    return out.getvalue()


def test_mask_survives_reordering_and_alias_reuse():
    rows = "[[*atom, !!str +0x3], null, ['+2 ', 0]]"
    document = f"stored: &rows {rows}\nAdvanced: {{cluster_atom_indices: *rows}}"
    assert yaml.load(BASE + document, Loader=cli._ConfigLoader)["stored"] == [["010", "+0x3"], None, ["+2 ", 0]]
    result = packet(document)
    assert result == packet("Advanced: {cluster_atom_indices: [[8, 3], [], [2, 0]]}")
    assert result.split()[-12:] == "2 2 2 0 0 2 8 3 1 0 3 0".split()


@pytest.mark.parametrize("raw", ["null", "~", "", "[]", "[~, [], null]"])
def test_no_custom_mask_matches_omitted_option(raw):
    assert packet(f"Advanced:\n  cluster_atom_indices: {raw}") == packet("")


@pytest.mark.parametrize("raw", [
    "0b10", "1_0", "1:00", "08", "' 2'", "0x80000000", "null", "false", "[3]", "!unknown 2",
])
def test_invalid_element_prevents_dispatch(raw, tmp_path, monkeypatch, capsys):
    path = tmp_path / "config.yaml"
    path.write_text(BASE + f"Advanced: {{cluster_atom_indices: [[], [1, {raw}]]}}")
    monkeypatch.setattr(cli, "execute", lambda *_: pytest.fail("invalid atom reached execute"))
    assert cli.main([str(path)]) == 2
    assert "Advanced.cluster_atom_indices[1][1]" in capsys.readouterr().err


@pytest.mark.parametrize("raw", ["[1, 2]", "{foo: 1}", "[!invalid [2]]", "['null']"])
def test_malformed_mask_does_not_silently_fall_back(raw):
    with pytest.raises(ValueError, match="Advanced.cluster_atom_indices"):
        packet(f"Advanced: {{cluster_atom_indices: {raw}}}")


@pytest.mark.parametrize("raw", ["'-1'", "'020'"])
def test_local_range_still_checked_for_the_selected_ligand(raw):
    with pytest.raises(ValueError, match="invalid clustering atom for lig2"):
        packet(f"Advanced: {{cluster_atom_indices: [null, [], [{raw}]]}}")
