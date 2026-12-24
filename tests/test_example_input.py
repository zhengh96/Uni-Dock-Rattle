"""Synthetic structures. Stop at the actual process boundary without starting dock."""
from hashlib import sha256
import json
from pathlib import Path

import pytest
import yaml
from rdkit import Chem
from rdkit.Chem import rdDistGeom, rdPartialCharges

from scripts import example_input as example
from scripts import preview_user
from ud2 import cli, dms


def molecule(smiles, explicit=True):
    mol = Chem.MolFromSmiles(smiles)
    if explicit:
        mol = Chem.AddHs(mol)
    assert rdDistGeom.EmbedMolecule(mol, randomSeed=137) == 0
    return mol


def sdf(mol):
    mol.SetProp("_Name", "synthetic")
    return (Chem.MolToMolBlock(mol) + "$$$$\n").encode()


@pytest.fixture
def case(tmp_path):
    ligand = tmp_path/"a.sdf"
    receptor = tmp_path/"b.pdb"
    ligand.write_bytes(sdf(molecule("CCO")))
    receptor.write_text(Chem.MolToPDBBlock(molecule("NCC(=O)O")))
    return ligand, receptor, tmp_path/"prepared", [0., 0., 0.]


def test_generated_request_matches_cli_before_launch(case, monkeypatch):
    ligand, receptor, root, center = case
    pin = example.prepare(*case)
    moved = root.rename(root.with_name("moved"))
    assert sha256((moved/"manifest.json").read_bytes()).hexdigest() == pin
    report = example.check(ligand, receptor, moved, center, pin)
    assert report["qualified"] is False and str(root.parent) not in json.dumps(report)
    request = (moved/"request.txt").read_text()
    assert request.startswith("DOCK3 1 1234567 64 20 ")
    assert "\nRD3 -10.0 -10.0 -10.0 10.0 10.0 10.0 1\n" in request
    # Capture exactly what the normal CLI would send. No substitute response.
    calls = []
    def stop(argv, **kwargs):
        calls.append(kwargs["input"])
        raise RuntimeError("stop before numerical process")
    monkeypatch.chdir(moved)
    monkeypatch.setattr("ud2.runner.subprocess.run", stop)
    assert cli.main(["input.yaml"], binary=Path(cli.__file__)) == 2
    assert calls == [request]


def test_thorough_and_free_send_identical_requests(case, monkeypatch):
    example.prepare(*case)
    monkeypatch.chdir(case[2])
    path = Path("input.yaml")
    config = yaml.safe_load(path.read_bytes())
    requests = []

    def capture(argv, **kwargs):
        requests.append(kwargs["input"].encode())
        raise RuntimeError("stop before numerical process")

    monkeypatch.setattr("ud2.runner.subprocess.run", capture)
    for mode in ("thorough", "free"):
        config["Settings"]["search_mode"] = mode
        if mode == "free":
            config["Advanced"].update(exhaustiveness=69, mc_steps=20)
        path.write_text(yaml.safe_dump(config))
        assert cli.main([str(path)], binary=Path(cli.__file__)) == 2
    preset, free = requests
    assert preset.startswith(b"DOCK3 1 1234567 69 20 11 5 ")
    assert b"\nRD3 " in preset and preset == free


def test_independent_molecular_fields(case):
    ligand, receptor, root, _ = case
    example.prepare(*case)
    mol = Chem.SDMolSupplier(str(ligand), removeHs=False)[0]
    rdPartialCharges.ComputeGasteigerCharges(mol)
    rec = Chem.MolFromPDBFile(str(receptor), removeHs=False, proximityBonding=False)
    for key, model, kinds in (("ligand", mol, [2, 3, 11]), ("receptor", rec, [7, 3, 3, 10, 11])):
        path = root/"data"/(key+".dms")
        title, atoms, bonds, types = preview_user.graph(path.read_bytes())
        assert types == kinds
        assert atoms == [(a.GetAtomicNum(), 0) for a in model.GetAtoms()]
        assert bonds == {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx()))): b.GetBondTypeAsDouble()
                         for b in model.GetBonds()}
        decoded, = dms.load(path, receptor=key=="receptor")
        assert [a.xyz for a in decoded.atoms] == list(map(tuple, model.GetConformer().GetPositions()))
        charges = ([a.GetDoubleProp("_GasteigerCharge") for a in mol.GetAtoms()]
                   if key=="ligand" else [0.0]*model.GetNumAtoms())
        assert [a.charge for a in decoded.atoms] == charges
    assert dms.load(root/"data/ligand.dms")[0].name == "synthetic"


def test_aromatic_ring_with_terminal_hydroxyl(case):
    ligand, _, root, _ = case
    ligand.write_bytes(sdf(molecule("Oc1ccccc1")))
    example.prepare(*case)
    mol, = dms.load(root/"data/ligand.dms")
    assert [a.kind for a in mol.atoms[:7]] == [11, 3, 2, 2, 2, 2, 2]
    assert [i for i, a in enumerate(mol.atoms) if a.aromatic] == list(range(1, 7))
    assert sum(order == 2 for _, _, order in mol.bonds) == 3
    assert not mol.torsions and not mol.penalties


@pytest.mark.parametrize("smiles,nitrogen", [("CC(=O)N", 5), ("CC#N", 6), ("CN(C)C", 4)])
def test_receptor_nitrogen(case, smiles, nitrogen):
    _, receptor, root, _ = case
    receptor.write_text(Chem.MolToPDBBlock(molecule(smiles)))
    example.prepare(*case)
    mol, = dms.load(root/"data/receptor.dms", receptor=True)
    assert [a.kind for a in mol.atoms if a.element == 7] == [nitrogen]


def test_dangling_conect_serial(case):
    _, receptor, root, _ = case
    receptor.write_text(receptor.read_text().replace("END\n", "CONECT    199999\nEND\n"))
    with pytest.raises(ValueError):
        example.prepare(*case)
    assert not root.exists()


@pytest.mark.parametrize("forward,reverse", [(2, 0), (0, 2), (2, 2)])
def test_one_or_both_directions_retain_a_double_bond(case, forward, reverse):
    _, receptor, root, _ = case
    text = receptor.read_text()
    assert "CONECT    3    4    4    5" in text
    text = text.replace("    3    4    4", "    3" + "    4"*forward)
    if reverse:
        text = text.replace("END\n", "CONECT    4" + "    3"*reverse + "\nEND\n")
    receptor.write_text(text)
    example.prepare(*case)
    bonds = preview_user.graph((root/"data/receptor.dms").read_bytes())[2]
    assert bonds[2, 3] == 2


@pytest.mark.parametrize("extra", ["CONECT    4    3", "CONECT    4    3    3    3",
                                    "CONECT    3    4    4", "CONECT    3    4"])
def test_conect_reports_cannot_disagree_or_repeat_a_direction(case, extra):
    _, receptor, root, _ = case
    receptor.write_text(receptor.read_text().replace("END\n", extra + "\nEND\n"))
    with pytest.raises(ValueError, match="CONECT"):
        example.prepare(*case)
    assert not root.exists()


def test_gly_carbonyl_requires_explicit_double(case):
    _, receptor, root, _ = case
    names = [" N  ", " CA ", " C  ", " O  ", " OXT"]
    rows = receptor.read_text().splitlines()
    for i, row in enumerate(rows):
        if row.startswith("HETATM"):
            name = names[i] if i < len(names) else row[12:16]
            rows[i] = "ATOM  " + row[6:12] + name + " GLY" + row[20:]
    raw = "\n".join(rows) + "\n"
    example.receptor_pdb(raw.encode())
    receptor.write_text(raw.replace("    3    4    4", "    3    4"))
    with pytest.raises(ValueError):
        example.prepare(*case)
    assert not root.exists()


@pytest.mark.parametrize("shift", [0, 1])
def test_preserve_supplied_receptor_kekule_assignment(case, shift):
    _, receptor, root, _ = case
    rows = Chem.MolToPDBBlock(molecule("c1ccccc1")).split("CONECT", 1)[0]
    expected = {}
    for source in range(1, 7):
        target = source % 6 + 1
        count = 1 + (source + shift) % 2
        rows += f"CONECT{source:5}" + f"{target:5}" * count + f"{source+6:5}\n"
        expected[tuple(sorted((source-1, target-1)))] = count
        expected[source-1, source+5] = 1
    receptor.write_text(rows + "END\n")
    example.prepare(*case)
    assert preview_user.graph((root/"data/receptor.dms").read_bytes())[2] == expected


@pytest.mark.parametrize("bond", [Chem.BondType.DATIVE, Chem.BondType.ZERO])
def test_non_covalent_bonds_rejected_even_if_numerical_order_looks_valid(bond):
    mol = molecule("CCO")
    mol.GetBondWithIdx(0).SetBondType(bond)
    with pytest.raises(ValueError, match="unsupported bond"):
        example.validate(mol, {1, 6, 8})
    with pytest.raises(ValueError):
        example.ligand_sdf(sdf(mol))


def test_reject_overridden_sdf_title(case):
    ligand, _, root, _ = case
    ligand.write_bytes(ligand.read_bytes().replace(b"$$$$", b">  <_Name>\nother\n\n$$$$"))
    with pytest.raises(ValueError):
        example.prepare(*case)
    assert not root.exists()


@pytest.mark.parametrize("smiles", ["CCCC", "[Na+]", "CC.CC", "C[O-]", "[13CH3]CO", "CCN"])
def test_outside_ligand_scope(case, smiles):
    case[0].write_bytes(sdf(molecule(smiles)))
    with pytest.raises(ValueError):
        example.prepare(*case)
    assert not case[2].exists()


@pytest.mark.parametrize("fault", ["missing-h", "two", "conect", "alt", "far", "nan"])
def test_missing_or_ambiguous_input(case, fault):
    ligand, receptor, root, center = case
    if fault == "missing-h":
        ligand.write_bytes(sdf(molecule("CCO", explicit=False)))
    elif fault == "two":
        ligand.write_bytes(ligand.read_bytes()*2)
    elif fault == "conect":
        receptor.write_text(receptor.read_text().split("CONECT")[0]+"END\n")
    elif fault == "alt":
        text = receptor.read_text()
        receptor.write_text(text[:16]+"B"+text[17:])
    else:
        center[0] = 500. if fault=="far" else float("nan")
    with pytest.raises(ValueError):
        example.prepare(*case)
    assert not root.exists()


@pytest.mark.parametrize("fault", ["pin", "source", "center", "input.yaml", "data/receptor.dms",
                                   "data/ligand.dms", "request.txt", "manifest.json", "extra"])
def test_replay_refuses_drift(case, fault):
    ligand, _, root, center = case
    pin = example.prepare(*case)
    with pytest.raises(FileExistsError):
        example.prepare(*case)
    if fault == "pin":
        pin = "0"*64
    elif fault == "source":
        ligand.write_bytes(sdf(molecule("CCO")).replace(b"synthetic", b"changed"))
    elif fault == "center":
        center[0] += 0.5
    else:
        with (root/fault).open("ab") as file:
            file.write(b" ")
    with pytest.raises(ValueError):
        example.check(*case, pin)
