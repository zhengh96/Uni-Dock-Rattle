"""Synthetic checks for the single-contact diagnostic. No execution credit."""
from fractions import Fraction as Q
import hashlib
import json
import math

import pytest

from examples.gradient import check


def test_switch_conventions_and_projection():
    # Independently write the expected three-point energy traces.
    h, w = 7 / 1024, .0265
    for name, levels, slopes, projected in (
        ("lower", (1, 1, 1-h), (0, w), 0),
        ("upper", (h, 0, 0), (w, 0), 0),
        ("oblique", (.4875+h, .4875, .4875-h), (w, w), w),
    ):
        axis = (2, -3, 6) if name == "oblique" else (7, 0, 0)
        gradients = [(s * axis[0]/7, s * axis[1]/7, s * axis[2]/7)
                     for s in (slopes[0], projected, slopes[1])]
        rows = [(-w * v, *g) for v, g in zip(levels, gradients, strict=True)]
        result = check.evaluate(name, rows)
        assert result["left"] == pytest.approx(slopes[0], abs=1e-12)
        assert result["right"] == pytest.approx(slopes[1], abs=1e-12)
        assert result["reported"] == pytest.approx(projected, abs=1e-12)
        assert result["centered"] == pytest.approx(sum(slopes)/2, abs=1e-12)


def test_realized_geometries_and_both_atom_types():
    for name, radius in (("lower", 4.3), ("upper", 5.3), ("oblique", 4.8125)):
        for step in (-1, 0, 1):
            a, b = check.cases(name, step)
            assert a.ligand == b.ligand and a.ligand.atoms[0].kind == 2
            i, j = a.receptor.atoms[0], b.receptor.atoms[0]
            assert i.xyz == j.xyz == (0., 0., 0.) and (i.kind, j.kind) == (2, 3)
            xyz = a.ligand.atoms[0].xyz
            assert sum(Q(x)**2 for x in xyz) == (Q(radius) + Q(7*step, 1024))**2


@pytest.mark.parametrize("bad", [0.01325, .0265, -.0265, math.nan])
def test_no_centered_difference_or_ramp_at_the_lower_knot(bad):
    rows = [(-.0265, 0., 0., 0.), (-.0265, bad, 0., 0.),
            (-.0265 * (1-7/1024), .0265, 0., 0.)]
    with pytest.raises(ValueError):
        check.evaluate("lower", rows)


@pytest.mark.parametrize("fault", ["swap", "reversed", "zero", "missing", "energy"])
def test_nonzero_gradient_controls(fault):
    rows = [[-.0265 * (.4875 - i * 7/1024), .0265*2/7, -.0265*3/7, .0265*6/7]
            for i in (-1, 0, 1)]
    if fault == "swap":
        rows[1][2], rows[1][3] = rows[1][3], rows[1][2]
    if fault == "reversed":
        rows[1][1:] = [-x for x in rows[1][1:]]
    if fault == "zero":
        rows[1] = [0.] * 4
    if fault == "missing":
        rows.pop()
    if fault == "energy":
        rows[0][0] += 1e-6
    with pytest.raises(ValueError):
        check.evaluate("oblique", rows)


@pytest.mark.parametrize("fault", ["hash", "verdict", "executable", "missing", "mode", "index_link", "clean"])
def test_check_binary_before_launch(tmp_path, fault):
    # Only file identity is tested. No fake process is run.
    names = ("enum_probe", "enum_probe.verdict")
    for name in names:
        (tmp_path/name).write_bytes(b"fixture")
    if fault != "mode":
        (tmp_path / "enum_probe").chmod(0o700)
    files = {"enum_probe/" + n: hashlib.sha256(b"fixture").hexdigest() for n in names}
    if fault == "missing":
        files.pop("enum_probe/enum_probe.verdict")
    raw = json.dumps(files).encode()
    (tmp_path/"hashes.json").write_bytes(raw)
    if fault == "index_link":
        (tmp_path / "hashes.json").rename(tmp_path / "alias")
        (tmp_path / "hashes.json").symlink_to("alias")
    if fault in ("verdict", "executable"):
        (tmp_path/names[int(fault == "verdict")]).write_bytes(b"changed")
    digest = "0"*64 if fault == "hash" else hashlib.sha256(raw).hexdigest()
    if fault == "clean":
        assert check.verify(tmp_path, digest) == files["enum_probe/enum_probe"]
    else:
        with pytest.raises(ValueError):
            check.verify(tmp_path, digest)
