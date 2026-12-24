"""Synthetic V2000 records only. No docking or original pilot output."""

from io import StringIO
from itertools import permutations
import json
import math

import pytest
from rdkit import Chem


def sdf(elements, xyz, edges=(), *, rank=None, charges=None, double=()):
    mol = Chem.RWMol()
    mol.SetProp("_Name", "synthetic")
    conf = Chem.Conformer(len(elements))
    for i, (symbol, point) in enumerate(zip(elements, xyz, strict=True)):
        atom = Chem.Atom("H" if symbol == "D" else symbol)
        if symbol == "D":
            atom.SetIsotope(2)
        atom.SetFormalCharge((charges or {}).get(i, 0))
        mol.AddAtom(atom)
        conf.SetAtomPosition(i, point)
    for pair in edges:
        mol.AddBond(*pair, Chem.BondType.DOUBLE if pair in double else Chem.BondType.SINGLE)
    mol.AddConformer(conf)
    if rank is not None:
        mol.SetProp("ud2_pose_index", str(rank))
    out = StringIO()
    with Chem.SDWriter(out) as writer:
        writer.write(mol)
    return out.getvalue().encode()


def atom(x=0, rank=None):
    return sdf("C", [(x, 0, 0)], rank=rank)


def test_exact_threshold_order_and_no_fit():
    from bench.pilot_distance import check

    poses = atom(2.0001, 2) + atom(-1.9999, 0) + atom(2, 1)
    rows = check(atom(), poses.replace(b"\n", b"\r\n"))
    assert json.loads(json.dumps(rows, allow_nan=False)) == rows
    for i, row in enumerate(rows):
        assert row["rank"] == i and row["mappings"] == row["ties"] == row["n"] == 1
        assert type(row["sumsq"]) is int and row["sumsq"] == (19999 + i)**2
        assert row["rmsd"] == pytest.approx((19999 + i) / 10000)
        assert row["under_2"] is (i == 0)


def test_threshold_uses_all_three_axes_and_number_of_heavy_atoms():
    from bench.pilot_distance import check

    crystal = sdf("CO", [(0, 0, 0), (1, 1, 1)], [(0, 1)])
    poses = b"".join(sdf("CO", [(0, 0, 0), (3, 1, z)], [(0, 1)], rank=i)
                     for i, z in enumerate((2.9999, 3.0, 3.0001)))
    rows = check(crystal, poses)
    assert [r["sumsq"] for r in rows] == [400000000 + n*n for n in (19999, 20000, 20001)]
    assert [r["under_2"] for r in rows] == [True, False, False]
    assert rows[1]["rmsd"] == 2 and rows[1]["n"] == 2


def test_permutation_ignores_explicit_hydrogens_including_deuterium():
    from bench.pilot_distance import check

    crystal = sdf("CDOH", [(0, 0, 0), (8, 2, 3), (1, 0, 0), (9, 1, 0)], [(0, 1), (0, 2), (2, 3)])
    pose = sdf("OC", [(1, 0, 0), (0, 0, 0)], [(0, 1)], rank=0)
    row, = check(crystal, pose)
    assert (row["n"], row["sumsq"], row["mappings"]) == (2, 0, 1)


def test_relaxing_bond_order_and_charge_can_only_certify_exclusions():
    from bench.pilot_distance import check

    xyz = [(-3, 0, 0), (0, 0, 0), (3, 0, 0)]
    edges = [(0, 1), (1, 2)]
    crystal = sdf("OCO", xyz, edges, charges={2: -1}, double=[(0, 1)])
    pose = sdf("OCO", xyz[::-1], edges, rank=0, double=[(0, 1)])
    row, = check(crystal, pose)
    assert (row["mappings"], row["ties"], row["sumsq"]) == (2, 1, 0)


def test_exact_ties_without_fitting_or_reflection():
    from bench.pilot_distance import check

    crystal = sdf("CC", [(-1, 0, 0), (1, 0, 0)], [(0, 1)])
    pose = sdf("CC", [(0, -1, 0), (0, 1, 0)], [(0, 1)], rank=0)
    row, = check(crystal, pose)
    assert row["mappings"] == row["ties"] == 2
    assert row["sumsq"] == 400000000 and row["rmsd"] == pytest.approx(math.sqrt(2))


def test_small_cycle_matches_independent_factorial_oracle():
    from bench.pilot_distance import check

    edges = [(i, (i+1) % 6) for i in range(6)]
    bonds = {frozenset(pair) for pair in edges}
    original = [(i, i*i, -i) for i in range(6)]
    moved = [(1, 2, 3), (4, 5, 6), (2, 3, 4), (3, 4, 5), (6, 7, 8), (5, 6, 7)]
    costs = []
    for perm in permutations(range(6)):
        if {frozenset((perm[i], perm[j])) for i, j in edges} == bonds:
            costs.append(10**8 * sum((moved[i][k] - original[perm[i]][k])**2
                                     for i in range(6) for k in range(3)))
    row, = check(sdf("CCCCCC", original, edges), sdf("CCCCCC", moved, edges, rank=0))
    assert row["mappings"] == len(costs) == 12
    assert row["sumsq"] == min(costs) and row["ties"] == costs.count(min(costs))


def test_mapping_cap_rejects_even_after_zero_cost():
    from bench.pilot_distance import check

    points = [(1, 1, 0), (-1, 1, 0), (-1, -1, 0), (1, -1, 0)]
    edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
    crystal, pose = (sdf("CCCC", points, edges, rank=i) for i in (None, 0))
    row, = check(crystal, pose, max_mappings=8)
    assert row["sumsq"] == 0 and row["mappings"] == 8
    with pytest.raises(ValueError, match="mapping"):
        check(crystal, pose, max_mappings=7)
    for cap in (True, 0, -1, 8.0):
        with pytest.raises(ValueError):
            check(crystal, pose, max_mappings=cap)


def test_graph_not_just_distances_elements_or_local_degrees():
    from bench.pilot_distance import check

    points = [(i, 0, 0) for i in range(6)]
    ring = [(i, (i + 1) % 6) for i in range(6)]
    triangles = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)]
    crystal = sdf("CCCCCC", points, ring)
    for elements, edges in [("CCCCCC", triangles), ("CCCCCC", ring[:-1]), ("CCCCCN", ring)]:
        with pytest.raises(ValueError):
            check(crystal, sdf(elements, points, edges, rank=0))


def test_disconnected_components_must_move_as_whole_graphs():
    from bench.pilot_distance import check

    edges = [(0, 1), (1, 2), (3, 4), (4, 5)]
    original = [(x, 0, 0) for x in (0, 1, 2, 10, 11, 12)]
    moved = [(x, 0, 0) for x in (10, 1, 2, 0, 11, 12)]
    # Independent per-element assignments would score zero by swapping the carbons only.
    row, = check(sdf("CNOCNO", original, edges), sdf("CNOCNO", moved, edges, rank=0))
    assert row["mappings"] == 2 and row["ties"] == 1
    assert row["sumsq"] == 200 * 10**8 and not row["under_2"]


def test_search_budget_exhaustion_and_late_broken_graph_fail_the_whole_input(monkeypatch):
    from bench import pilot_distance

    with pytest.raises(ValueError):
        pilot_distance.check(atom(), atom(1, 0) + sdf("N", [(1, 0, 0)], rank=1))
    monkeypatch.setattr(pilot_distance, "MAX_TRIALS", 1)
    xyz = [(0, 0, 0), (1, 0, 0)]
    with pytest.raises(ValueError, match="search limit"):
        pilot_distance.check(sdf("CN", xyz, [(0, 1)]), sdf("CN", xyz, [(0, 1)], rank=0))


def test_atomic_number_constrains_an_otherwise_symmetric_pair():
    from bench.pilot_distance import check

    points = [(0, 0, 0), (3, 0, 0)]
    row, = check(sdf("CN", points, [(0, 1)]), sdf("CN", points[::-1], [(0, 1)], rank=0))
    assert row["mappings"] == 1 and row["sumsq"] == 18 * 10**8 and not row["under_2"]


@pytest.mark.parametrize("case", ["empty", "no heavy", "wildcard", "two crystals", "truncated",
                                  "truncated tail", "lost tag", "duplicate tag", "lost rank",
                                  "duplicate rank", "wrong format", "overprecision", "infinite", "garbage"])
def test_reject_malformed_or_incomplete_records(case):
    from bench.pilot_distance import check

    crystal, pose = atom(), atom(0, 0)
    if case == "empty":
        pose = b""
    if case in ("no heavy", "wildcard"):
        crystal = sdf("H" if case == "no heavy" else "*", [(0, 0, 0)])
    if case == "two crystals":
        crystal *= 2
    if case == "truncated":
        crystal = crystal.split(b"$$$$")[0]
    if case == "truncated tail":
        pose += atom(0, 1)[:45]
    if case == "lost tag":
        pose = atom()
    if case == "duplicate tag":
        pose = pose.replace(b"$$$$", b">  <ud2_pose_index>\n0\n\n$$$$")
    if case == "lost rank":
        pose = atom(0, 1)
    if case == "duplicate rank":
        pose *= 2
    if case == "wrong format":
        crystal = crystal.replace(b"V2000", b"V3000")
    if case in ("overprecision", "infinite", "garbage"):
        field = {"overprecision": b"   0.00001", "infinite": b"       inf", "garbage": b"   0.0000x"}[case]
        pose = pose.replace(b"    0.0000", field, 1)
    with pytest.raises(ValueError):
        check(crystal, pose)
