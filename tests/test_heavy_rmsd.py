"""Explicit hydrogen must never contribute to symmetry-corrected heavy-atom RMSD."""

import pytest
from rdkit import Chem

from bench.redock import receptor_frame_rmsd


def imine():
    options = Chem.SmilesParserParams()
    options.removeHs = False
    molecule = Chem.MolFromSmiles(r"[H]/N=C(/C)F", options)
    conf = Chem.Conformer(5)
    for i, p in enumerate(((0, 1, 0), (0, 0, 0), (1, 0, 0), (2, -1, 0), (2, 1, 0))):
        conf.SetAtomPosition(i, p)
    molecule.AddConformer(conf)
    return molecule


def test_explicit_stereo_hydrogen_cannot_change_distance_or_atom_matching():
    # As in 5SAK, a stereo-defining H survives the default RemoveHs call.
    fixed = imine()
    assert Chem.RemoveHs(fixed).GetNumAtoms() > fixed.GetNumHeavyAtoms()
    pose = Chem.Mol(fixed)
    Chem.RemoveStereochemistry(pose)
    assert receptor_frame_rmsd(pose, fixed) == 0.0
    assert fixed.GetBondWithIdx(1).GetStereo() != Chem.BondStereo.STEREONONE


@pytest.mark.parametrize("mass", [0, 2, 3])
def test_moving_only_hydrogen_has_zero_heavy_rmsd(mass):
    crystal = imine()
    crystal.GetAtomWithIdx(0).SetIsotope(mass)
    pose = Chem.Mol(crystal)
    conf = pose.GetConformer()
    conf.SetAtomPosition(0, (30, 30, 30))
    assert receptor_frame_rmsd(pose, crystal) == 0.0
    conf.SetAtomPosition(1, (0, 0, 2))
    assert receptor_frame_rmsd(pose, crystal) == pytest.approx(1.0)


def test_no_heavy_atoms_is_invalid():
    hydrogen = Chem.MolFromSmiles("[H][H]")
    with pytest.raises(ValueError, match="heavy atom counts"):
        receptor_frame_rmsd(hydrogen, hydrogen)
