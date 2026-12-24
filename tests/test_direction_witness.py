"""Adversarial controls for the selected branch of the angular maximum."""
import json
import math

import pytest


def roster():
    from bench.direction_witness import cases

    rows = list(cases())
    assert len(rows) == 8
    return {c.name: c for c in rows}


def test_first_ligand_hydrogen_follows_atom_indices_even_with_reversed_bonds():
    from bench.direction_witness import reference

    rows = roster()
    a, b, c = (rows[name] for name in ("ligand-up", "ligand-down", "ligand-second"))
    assert [j for i, j, _ in a.ligand.bonds if j in (1, 2)] == [2, 1]
    up, down, second = map(reference, (a, b, c))
    assert up["selected"] == down["selected"] == "ligand:1"
    assert second["selected"] == "ligand:2"
    w = up["weights"]
    assert 0 < w["ligand:1"] == w["ligand:2"] < 1
    assert second["weights"]["ligand:1"] < second["weights"]["ligand:2"]
    x, y, z = (r["expected"] for r in (up, down, second))
    assert x[0] == y[0] == z[0] < 0
    assert x[5] == -y[5] == -z[8] > .01
    assert x[7:10] == y[7:10] == z[4:7] == [0.] * 3
    assert x[2] == -y[2] < -.01


def test_receptor_tie_depends_on_bond_order_and_moves_only_ligand_acceptor():
    from bench.direction_witness import reference

    rows = roster()
    a, b = (rows[name] for name in ("receptor-up", "receptor-down"))
    assert a.receptor.atoms == b.receptor.atoms
    assert a.receptor.bonds != b.receptor.bonds
    up, down = map(reference, (a, b))
    assert up["selected"] == "receptor:1" and down["selected"] == "receptor:2"
    x, y = up["expected"], down["expected"]
    assert len(x) == len(y) == 4
    assert x[:2] == y[:2] and x[2] == -y[2] < -.001


def test_unequal_roles_resolve_the_two_limits_of_the_exact_tie():
    from bench.direction_witness import reference

    rows = roster()
    tie, fwd, rev = (reference(rows["role-"+k]) for k in ("tie", "forward", "reverse"))
    assert tie["selected"] == fwd["selected"] == "ligand:1"
    assert rev["selected"] == "receptor:1"
    assert tie["weights"]["ligand:1"] == tie["weights"]["receptor:1"]
    assert fwd["weights"]["ligand:1"] > fwd["weights"]["receptor:1"]
    assert rev["weights"]["ligand:1"] < rev["weights"]["receptor:1"]
    x, y = tie["expected"], rev["expected"]
    assert x == fwd["expected"]
    assert x[0] == y[0] and x[5] > .01
    assert y[4:] == [0.] * 3 and y[2] < -.001
    assert abs(x[2] - y[2]) > .01


@pytest.mark.parametrize("name", ["ligand-up", "ligand-down", "receptor-up", "receptor-down", "role-tie"])
def test_equal_energy_with_wrong_maximizer_fails(name):
    from bench.direction_witness import reference, validate

    case = roster()[name]
    row = reference(case)
    other, = row["tied_alternatives"].values()
    assert row["expected"][0] == other[0]
    with pytest.raises(ValueError, match="gradient"):
        validate(case, other)


def test_reject_missing_nonfinite_and_lost_gradient_including_common_radial_error():
    from bench.direction_witness import reference, validate

    case = roster()["role-reverse"]
    src = reference(case)["expected"]
    for bad in (src[:-1], [math.nan, *src[1:]], [src[0], 0., *src[2:]], [*src[:-1], .1]):
        with pytest.raises(ValueError):
            validate(case, bad)


def test_checker_keeps_each_input_and_observation(monkeypatch):
    from bench import direction_witness as witness

    def synthetic(program, case):
        assert program == "test" and case.angular
        return tuple(witness.reference(case)["expected"])

    monkeypatch.setattr(witness, "run_probe", synthetic)
    records = json.loads(json.dumps(witness.check("test"), allow_nan=False))
    assert [r["name"] for r in records] == list(roster())
    for row in records:
        assert row["rd3"].startswith("RD3 ") and row["rd3"].endswith("\n")
        assert row["actual"] == row["expected"]
