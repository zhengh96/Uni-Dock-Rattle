"""Bounds controls for the full ligand array, including atoms absent from the contact mask."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_same_address_is_insufficient():
    expected = stored = 1
    assert expected == stored
    finite = [-0.0]
    with pytest.raises(IndexError):
        finite[stored] += 0.0
    total = {1: -0.0}
    total[stored] += 0.0
    assert total[stored].hex() == (0.0).hex()


def test_full_ligand_numbering_aliases_and_skips():
    kinds = [1, 1, 1, 1, 0]
    anchors = [4]
    rings = [(False, [4, 3, 2, 1, 0]), (True, [0, 1, 2, 3, 4])]
    quads = [(False, (4, 2, 1, 0)), (True, (1, 2, 3, 4))]
    ids = anchors + [i for live, ring in rings if live for i in ring]
    ids += [i for live, row in quads if live for i in row]
    assert ids == [4, 0, 1, 2, 3, 4, 1, 2, 3, 4]
    assert all(0 <= i < len(kinds) for i in ids)
    assert ids.count(4) == 3 and ids[0] >= sum(kind != 0 for kind in kinds)
    assert len(set(ids)) != len(ids)


def test_in_range_substitutions_can_evade_final_value_checks():
    ring = [0, 1, 2, 3, 4]
    wrong_ring = list(reversed(ring))
    quad = [1, 2, 3, 4]
    wrong_quad = [1, 2, 3, 0]
    assert set(ring) == set(wrong_ring) and ring != wrong_ring
    assert quad != wrong_quad
    assert all(0 <= i < 5 for i in ring + wrong_ring + quad + wrong_quad)
    # The mathematical ledger is valid for five slots but not for four.
    for ids in (ring, wrong_ring, quad):
        assert not all(i < 4 for i in ids)
    fields = []
    for schedule in (ring + quad, wrong_ring + wrong_quad):
        g = [0.0] * 5
        for site in schedule:
            g[site] += 0.0
        fields.append([word.hex() for word in g])
    assert fields[0] == fields[1]


def test_host_index_guards():
    source = (ROOT / "physics/src/input.rs").read_text()
    assert 'if i >= n { return Err("atom index outside molecule"); }' in source
    assert "atom: reader.id(g.xyz.len())?" in source
    assert "let i = reader.id(g.xyz.len())?;" in source
    assert "let quadrangle = self.quad(n)?;" in source
    assert "let q = [self.id(n)?, self.id(n)?, self.id(n)?, self.id(n)?];" in source
    workspace = (ROOT / "physics/src/search.rs").read_text()
    assert "g: vec![[0.0; 3]; initial.xyz.len()]" in workspace


def test_range_declarations():
    source = (ROOT / "roundoff/src/CartesianTailRange.antt").read_text()
    for name in ("same_bad", "anchors", "rings", "penalties", "tail", "outside",
                 "replay", "refuted", "substitution", "empty", "witness"):
        assert f"pub {name} :" in source
