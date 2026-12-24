"""Synthetic checks for the TYK2 comparison. No engine or protected data."""
from contextlib import closing
from decimal import Decimal
import json
import sqlite3
import sys

import pytest
from rdkit import Chem

from bench import short_search as ss


ATOMS = [(6, 0., 1., -1.), (8, 1., 2., 3.)]
BONDS = [(0, 1, 1)]
XYZ = [a[1:] for a in ATOMS]


def test_one_factor_controls(tmp_path):
    cases = ss.schedule(tmp_path)
    assert list(cases) == ["short", "warm", "input", "starts", "wide", "raw", "local", "refine8", "mc8"]
    baseline = cases["short"]
    assert baseline["Advanced"] == dict(seed=9996, ff_minimize_steps=0, exhaustiveness=2,
                                        mc_steps=1, opt_steps=1, refine_steps=1, num_pose=2,
                                        tor_lib=False, randomize=True)
    for name, change in [("warm", dict(randomize=False)), ("refine8", dict(refine_steps=8)),
                         ("mc8", dict(mc_steps=8))]:
        assert cases[name] == baseline | {"Advanced": baseline["Advanced"] | change}
    for name, task in [("input", "score"), ("starts", "randomize")]:
        assert cases[name] == baseline | {"Settings": baseline["Settings"] | dict(task=task)}
    wide = baseline["Advanced"] | dict(rmsd_limit=0, energy_range=1e9)
    assert cases["wide"]["Advanced"] == wide
    assert cases["raw"]["Advanced"] == wide | dict(opt_steps=0, refine_steps=0)
    assert cases["local"]["Advanced"] == wide | dict(refine_steps=0)


def test_one_physical_coordinate_request(tmp_path):
    db = tmp_path / "fixed.sqlite"
    common = ss.fixed(db, [(0.1, -3.2, -1), XYZ[1]])
    with closing(sqlite3.connect(db)) as con:
        [(name, rank, text)] = con.execute("SELECT name,rank,xyz FROM selected_poses").fetchall()
    assert (name, rank) == ("", 0)
    assert text.split()[0] == "0.100000001490116119384765625"
    assert list(map(Decimal, text.split())) == [Decimal.from_float(c) for row in common for c in row]
    with pytest.raises(FileExistsError):
        ss.fixed(db, XYZ)
    with pytest.raises(ValueError):
        ss.fixed(tmp_path / "bad", [(0, float("nan"), 1)])


def example(path, *, rank=0, smiles="CO", score="3.000", drift=0):
    mol = Chem.MolFromSmiles(smiles)
    conf = Chem.Conformer(2)
    for i, (x, y, z) in enumerate(XYZ):
        conf.SetAtomPosition(i, (x + drift, y, z))
    mol.AddConformer(conf)
    mol.SetProp("ud2_molecule_name", "")
    mol.SetProp("ud2_pose_index", str(rank))
    for name, value in dict(pose_score=score, pose_inter="1", pose_intra="2",
                            pose_penalty="0", affinity_score="-1", binding_free_energy="-1").items():
        mol.SetProp("vina_" + name, value)
    for term in ("inter_energy", *ss.TERMS):
        mol.SetProp("atom_" + term, "0.0000 0.0000")
    with Chem.SDWriter(str(path)) as writer:
        writer.write(mol)


def test_sdf_and_fixed_coordinate_identity(tmp_path):
    path = tmp_path / "poses.sdf"
    example(path)
    [pose] = ss.read(path, ATOMS, BONDS, XYZ)
    assert pose["xyz"] == XYZ and pose["pose_score"] == 3
    for fault in [dict(rank=1), dict(smiles="OC"), dict(smiles="C=O"),
                  dict(score="nan"), dict(drift=.0002)]:
        example(path, **fault)
        with pytest.raises(ValueError):
            ss.read(path, ATOMS, BONDS, XYZ)
    example(path, score="3.003")
    assert ss.read(path, ATOMS, BONDS, XYZ)[0]["balance_error"] == pytest.approx(.003)
    path.write_bytes(path.read_bytes()[:-5])
    with pytest.raises(ValueError):
        ss.read(path, ATOMS, BONDS, XYZ)


def test_receptor_frame_matching_is_unaligned_and_permutation_invariant():
    left = [XYZ, [(10, 1, -1), (11, 2, 3)]]
    assert ss.bottleneck(left, left[::-1], ATOMS) == 0
    assert ss.bottleneck(left[:1], left[1:], ATOMS) == 10
    assert ss.bottleneck(left, left[:1], ATOMS) is None


def test_attribution_must_survive_both_scorers_and_replay():
    raw = [0.510, 127.520]
    matrix = [[.511, 127.522], [.512, 127.519]]  # rows = scorer, columns = source
    result = ss.compare(raw, matrix, valid=True)
    assert result["structure_dominates"]
    assert result["within"] == pytest.approx([127.011, 127.007])
    assert result["between"] == pytest.approx([.001, -.003])
    assert result["residual"] == pytest.approx([-.001, .001])
    assert not ss.compare(raw, matrix, valid=False)["structure_dominates"]
    for altered in [[[.51, .52], [127.51, 127.52]], [[.51, 127.50], [.51, 127.52]],
                    [[.62, 127.52], [.62, 127.52]], [[127.52, .51], [127.52, .51]]]:
        assert not ss.compare(raw, altered, valid=True)["structure_dominates"]


@pytest.mark.parametrize("status", [0, 9])
def test_missing_result_and_nonzero_exit_keep_evidence(tmp_path, status):
    cfg = ss.schedule(tmp_path)["short"]
    root = tmp_path / "call"
    cmd = [sys.executable, "-c", f"print('recorded'); raise SystemExit({status})"]
    result = ss.invoke(root, cmd, cfg, ATOMS, BONDS, None)
    assert result["exit"] == status and result["error"] and "poses" not in result
    assert (root / "console.log").read_text().strip() == "recorded"
    assert json.loads((root / "receipt.json").read_text()) == result
    with pytest.raises(FileExistsError):
        ss.invoke(root, cmd, cfg, ATOMS, BONDS, None)
