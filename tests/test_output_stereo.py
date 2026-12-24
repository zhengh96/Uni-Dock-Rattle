"""Round-trip the real SDWriter settings through RDKit's 3D SDF reader."""
import io
import os

import pytest
from rdkit import Chem

from ud2.dms import Atom, Molecule, load
from ud2.output import molecule


def sdf(mol, xyz):
    result = io.StringIO()
    with Chem.SDWriter(result) as writer:
        writer.SetKekulize(False)
        writer.write(molecule(mol, xyz))
    return result.getvalue()


def alkene():
    # F-C=C-Cl. Start with Z, independently of the pose emitted later.
    xyz = [(-0.6, 1.1, 0.1), (0., 0., 0.1), (1.3, 0., 0.1), (2., 1.3, 0.1)]
    atoms = [Atom(z, p, 0., 1) for z, p in zip((9, 6, 6, 17), xyz)]
    return Molecule(0, 0, 4, "stereo", atoms, [(0, 1, 1), (1, 2, 2), (2, 3, 1)]), xyz


def read(block, remove_hs=False):
    supplier = Chem.ForwardSDMolSupplier(io.BytesIO(block.encode()), removeHs=remove_hs)
    result, = supplier
    assert result is not None
    return result


@pytest.mark.parametrize("side,expected", [(1.3, "STEREOZ"), (-1.3, "STEREOE")])
@pytest.mark.parametrize("wedge", [0, 1, 6])
def test_double_bond_follows_docked_pose_including_real_inversion(side, expected, wedge):
    mol, xyz = alkene()
    if wedge:
        mol.stereo[0, 1] = wedge
    xyz[-1] = (2., side, 0.1)
    block = sdf(mol, xyz)
    assert block.splitlines()[9][6:12] == "  2  0"
    result = read(block)
    assert str(result.GetBondBetweenAtoms(1, 2).GetStereo()) == expected
    assert result.GetConformer().GetPositions().tolist() == [list(p) for p in xyz]


@pytest.mark.parametrize("edge,code", [((1, 2), 3), ((2, 1), 3), ((0, 1), 4), ((1, 0), 4)])
def test_explicit_unknown_geometry_stays_unknown(edge, code):
    mol, xyz = alkene()
    mol.stereo[edge] = code
    block = sdf(mol, xyz)
    if code == 4:
        assert block.splitlines()[8][6:12] == "  1  4"
    assert read(block).GetBondBetweenAtoms(1, 2).GetStereo() == Chem.BondStereo.STEREOANY


def test_collinear_substituent_does_not_imply_a_configuration():
    mol, xyz = alkene()
    xyz[-1] = (2.6, 0., 0.1)
    assert read(sdf(mol, xyz)).GetBondBetweenAtoms(1, 2).GetStereo() == Chem.BondStereo.STEREOANY


@pytest.mark.parametrize("height,expected", [(0.8, "STEREOZ"), (-0.8, "STEREOE")])
def test_explicit_imine_hydrogen_is_a_stereo_reference(height, expected):
    # A minimal H-N=C(F)-Cl imine with a single explicit hydrogen.
    xyz = [(-0.5, 0.8, 0.1), (0., 0., 0.1), (1.3, 0., 0.1), (2., -1., 0.1), (2., 1., 0.1)]
    atoms = [Atom(z, p, 0., 1) for z, p in zip((1, 7, 6, 9, 17), xyz)]
    mol = Molecule(0, 0, 5, "imine", atoms, [(0, 1, 1), (1, 2, 2), (2, 3, 1), (2, 4, 1)])
    xyz[0] = (-0.5, height, 0.1)
    result = read(sdf(mol, xyz))
    bond = result.GetBondBetweenAtoms(1, 2)
    assert str(bond.GetStereo()) == expected
    assert list(bond.GetStereoAtoms()) == [0, 4]


def test_archived_5sak_coordinates_round_trip():
    if "STEREO_5SAK_DMS" not in os.environ:
        pytest.skip("requires the private PoseBuster 5SAK control artifacts")
    mol, = load(os.environ["STEREO_5SAK_DMS"], strict=False)
    assert not mol.stereo
    candidate, baseline = (Chem.SDMolSupplier(os.environ[key], removeHs=False)
                           for key in ("STEREO_5SAK_CANDIDATE", "STEREO_5SAK_BASELINE"))
    assert len(candidate) == len(baseline) == 10
    for i, (old, original) in enumerate(zip(candidate, baseline, strict=True)):
        assert old.GetBondBetweenAtoms(0, 13).GetStereo() == Chem.BondStereo.STEREOANY
        assert original.GetBondBetweenAtoms(0, 13).GetStereo() == Chem.BondStereo.STEREOZ
        xyz = old.GetConformer().GetPositions()
        block = sdf(mol, xyz)
        before = candidate.GetItemText(i).split("M  END", 1)[0].splitlines()[3:]
        after = block.split("M  END", 1)[0].splitlines()[3:]
        assert [(a, b) for a, b in zip(before, after, strict=True) if a != b] == [
            ("  1 14  2  3", "  1 14  2  0")]
        emitted = read(block)
        bond = emitted.GetBondBetweenAtoms(0, 13)
        assert bond.GetStereo() == Chem.BondStereo.STEREOZ
        assert list(bond.GetStereoAtoms()) == [18, 12]
        assert emitted.GetConformer().GetPositions().tolist() == xyz.tolist()
        assert read(block, remove_hs=True).GetBondBetweenAtoms(0, 13).GetStereo() == bond.GetStereo()
