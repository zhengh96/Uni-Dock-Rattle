import pytest
from rdkit import Chem

from bench.decomposition import components, TERMS


def test_seven_terms_and_decimal_rounding_limit():
    mol = Chem.MolFromSmiles("CO")
    for key in TERMS:
        mol.SetProp("atom_" + key, "0.1000 0.0000")
    mol.SetProp("atom_inter_energy", "0.7004 0.0000")
    assert components(mol, "atom", 2) == dict(n=2, five_term=0.2004, full=0.0004, allowance=0.0004)
    mol.SetProp("atom_inter_energy", "0.7005 0.0000")
    with pytest.raises(ValueError, match="does not reconcile"):
        components(mol, "atom", 2)
    mol.SetProp("atom_inter_energy", "0.7 0.0")
    with pytest.raises(ValueError, match="four-place"):
        components(mol, "atom", 2)
    mol.SetProp("atom_inter_energy", "0.7000")
    with pytest.raises(ValueError, match="wrong size"):
        components(mol, "atom", 2)
