"""Synthetic DMS and RDKit-written output files. No docking executable is used."""
from contextlib import closing
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest
from rdkit import Chem


@pytest.fixture
def pair(tmp_path):
    ligand = tmp_path / "my.input.dms"
    with closing(sqlite3.connect(ligand)) as db:
        db.executescript("""
            CREATE TABLE particle(id INTEGER PRIMARY KEY, anum INTEGER, x REAL, y REAL, z REAL, charge REAL);
            INSERT INTO particle VALUES (0,6,0,0,0,0), (1,7,1.48,0,0,1);
            CREATE TABLE ud2_atom_props(atom_id INTEGER PRIMARY KEY,vina_type INTEGER);
            INSERT INTO ud2_atom_props VALUES (0,2), (1,4);
            CREATE TABLE bond(p0 INTEGER, p1 INTEGER, [order] INTEGER);
            INSERT INTO bond VALUES (1,0,1);
            CREATE TABLE ud2_metadata(key TEXT, value TEXT);
            INSERT INTO ud2_metadata VALUES ('molecule_name','lower priority'), ('original_name','test ion');
            CREATE TABLE ud2_formal_charges(atom_id INTEGER, formal_charge INTEGER);
            INSERT INTO ud2_formal_charges VALUES (1,1);
        """)
    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir()
    two.mkdir()
    return ligand, one, two


def static_fields(mol, decomp):
    # Algebraic format fixture. No force-field parameters or geometry are evaluated.
    for name, value in dict(ff_total_energy=-2., ff_interaction_energy=-3.,
                            ff_intra_ligand_energy=1., ud2_ff_torsion_offset=-.5,
                            ud2_ff_total_dms_torsion=-1.5).items():
        mol.SetProp(name, f"{value:.3f}")
    if decomp:
        for field in ("total", "inter_lj", "inter_coulomb", "intra_lj", "intra_coulomb",
                      "torsion", "bond", "angle"):
            values = {"total": (-1., -1.), "inter_lj": (-1., -2.), "torsion": (0., 1.)}
            mol.SetProp("atom_ff_" + field, " ".join(f"{x:.4f}" for x in values.get(field, (0., 0.))))


def poses(count=2, *, title="test ion", smiles="C[NH3+]", decomp=False, fault=None, ff_rows=(),
          polar_first=False):
    buf = io.StringIO()
    options = Chem.SmilesParserParams()
    options.removeHs = False
    with Chem.SDWriter(buf) as writer:
        writer.SetKekulize(False)
        for i in range(count):
            mol = Chem.MolFromSmiles(smiles, options)
            conf = Chem.Conformer(mol.GetNumAtoms())
            for j in range(mol.GetNumAtoms()):
                conf.SetAtomPosition(j, (1.48*j, 0., 1.+i))
            mol.AddConformer(conf)
            mol.SetProp("_Name", title)
            mol.SetProp("ud2_molecule_name", title)
            mol.SetProp("ud2_pose_index", str(i))
            for key, value in dict(pose_score=-2+i, affinity_score=-3., binding_free_energy=-3.,
                                   intra_inter=-3., intra=0., inter=-3., box_penalty=0.,
                                   torsion_number_energy=0.).items():
                mol.SetProp("vina_" + key, f"{value:.3f}")
            for field in ("polar_env_raw", "arom_contact_raw", "torsion_strain_raw", "elec_neutral",
                          "elec_charged", "polar_env_burial", "polar_env_hbond_sat", "n_class"):
                mol.SetProp("ud2_" + field, "0.000")
            mol.SetProp("ud2_n_heavy", f"{mol.GetNumHeavyAtoms()}.000")
            heavy = [a for a in mol.GetAtoms() if a.GetAtomicNum() != 1]
            types = ["4.0000" if a.GetAtomicNum() == 7 else "2.0000" for a in heavy]
            classes = ["0.0000"] * len(heavy)
            if polar_first:
                types[0], classes[0] = "3.0000", "1.0000"
                mol.SetProp("ud2_n_class", "1.000")
            mol.SetProp("ud2_heavy_type", " ".join(types))
            mol.SetProp("ud2_heavy_class", " ".join(classes))
            for field in ("apolar", "polar", "hbond"):
                mol.SetProp("ud2_heavy_" + field, " ".join("0.0000" for _ in heavy))
            if decomp:
                for key, value in dict(pose_intra=1., pose_inter=-3+i, pose_penalty=0.).items():
                    mol.SetProp("vina_" + key, f"{value:.3f}")
            if i in ff_rows:
                static_fields(mol, decomp)
            if fault and i == 1:
                changes = fault if isinstance(fault, dict) else dict([fault])
                for key, value in changes.items():
                    if value is None:
                        mol.ClearProp(key)
                    else:
                        mol.SetProp(key, value)
            writer.write(mol)
    return buf.getvalue().encode()


def outputs(pair, raw):
    paths = [folder / "my.input_1.sdf" for folder in pair[1:]]
    for path in paths:
        path.write_bytes(raw)
    return paths


def pin(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(pair, num_pose=3):
    from scripts.preview_user import check
    return check(*pair, ligand_sha256=pin(pair[0]), num_pose=num_pose)


def test_one_script_outside_checkout(pair, tmp_path):
    first, second = outputs(pair, poses(decomp=True))
    script = tmp_path / "read.py"
    shutil.copyfile(Path(__file__).resolve().parents[1] / "scripts/preview_user.py", script)
    cmd = [sys.executable, "-I", "-B", script, *pair, "--ligand-sha256", pin(pair[0]), "--num-pose", "3"]
    options = dict(cwd=tmp_path, env=dict(os.environ, PATH=""), capture_output=True, timeout=20)
    result = subprocess.run(cmd, **options)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["ligand_sha256"] == pin(pair[0])
    assert data["sdf_sha256"] == pin(first) == pin(second)
    assert data["count"] == 2 and data["num_pose"] == 3
    assert [p["pose_score"] for p in data["poses"]] == [-2., -1.]
    assert str(tmp_path).encode() not in result.stdout and b"test ion" not in result.stdout
    second.write_bytes(poses())
    rejected = subprocess.run(cmd, **options)
    assert rejected.returncode != 0 and not rejected.stdout


@pytest.mark.parametrize("title", ["", "lower priority"])
def test_title_fallback_and_score_ties(pair, title):
    with closing(sqlite3.connect(pair[0])) as db:
        db.execute("DELETE FROM ud2_metadata WHERE key = 'original_name'")
        if not title:
            db.execute("DELETE FROM ud2_metadata")
        db.commit()
    outputs(pair, poses(title=title, fault=("vina_pose_score", "-2.000")))
    assert inspect(pair, 2)["count"] == 2


@pytest.mark.parametrize("fault", [
    ("_Name", "different"), ("ud2_molecule_name", "different"), ("ud2_pose_index", "0"),
    ("vina_pose_score", "nan"), ("vina_affinity_score", "-inf"), ("vina_inter", "inf"),
    ("vina_pose_score", None), ("vina_binding_free_energy", "-2.900"),
    ("vina_pose_intra", None), ("vina_pose_penalty", "0.003"),
    ("vina_pose_score", "-4.000"), ("ud2_torsion_strain_raw", "inf"),
    ("ud2_polar_env_raw", None), ("ud2_ring_bias_raw", "nan"),
    ("ud2_n_heavy", "1.000"),
])
def test_both_copies_corrupted_at_second_pose(pair, fault):
    outputs(pair, poses(decomp=True, fault=fault))
    with pytest.raises(ValueError):
        inspect(pair)


@pytest.mark.parametrize("smiles", ["[NH3+]C", "CN", "C=[NH2+]", "C.[NH4+]", "[13CH3][NH3+]", "CCO"])
def test_atom_order_charge_bond_and_isotope(pair, smiles):
    outputs(pair, poses(smiles=smiles))
    with pytest.raises(ValueError):
        inspect(pair)


@pytest.mark.parametrize("fault", ["more", "empty", "truncated", "duplicate", "xyz", "broken"])
def test_record_boundaries_and_fields(pair, fault):
    raw = poses()
    wrong = dict(more=poses(4), empty=b"", truncated=raw[:-5],
                 duplicate=raw.replace(b"$$$$", b">  <vina_pose_score>\nnan\n\n$$$$", 1),
                 xyz=raw.replace(b"    1.0000", b"       nan", 1),
                 broken=raw+b"malformed\n$$$$\n")[fault]
    assert wrong != raw
    outputs(pair, wrong)
    with pytest.raises(ValueError):
        inspect(pair)


@pytest.mark.parametrize("fault", ["different", "same", "extra", "subdir", "link", "hardlink", "other", "missing"])
def test_compare_every_directory_entry(pair, fault):
    first, second = outputs(pair, poses())
    if fault == "different":
        second.write_bytes(poses(1))
    elif fault == "same":
        pair = pair[0], pair[1], pair[1]
    elif fault == "extra":
        (first.parent / ".stale").touch()
    elif fault == "subdir":
        (second.parent / "out").mkdir()
    elif fault == "other":
        first.rename(first.with_name("wrong_1.sdf"))
    else:
        second.unlink()
        if fault == "link":
            second.symlink_to(first)
        if fault == "hardlink":
            second.hardlink_to(first)
    with pytest.raises(ValueError):
        inspect(pair)


@pytest.mark.parametrize("sql", [
    "INSERT INTO ud2_metadata VALUES ('sdf_natom','1')",
    "INSERT INTO ud2_metadata VALUES ('original_name','test ion')",
    "INSERT INTO ud2_formal_charges VALUES (1,1)",
    "INSERT INTO bond VALUES (0,1,1)",
    "UPDATE particle SET id=3 WHERE id=1",
    "UPDATE ud2_atom_props SET vina_type=0 WHERE atom_id=1",
    "CREATE TABLE ud2_molecules(molecule_id,atom_offset,natom);"
    "INSERT INTO ud2_molecules VALUES (0,0,1),(1,1,1)",
])
def test_unrepresentable_or_ambiguous_ligand(pair, sql):
    outputs(pair, poses())
    with closing(sqlite3.connect(pair[0])) as db:
        db.executescript(sql)
    with pytest.raises(ValueError):
        inspect(pair)


def test_pin_before_parsing_and_integer_limit(pair):
    from scripts.preview_user import check
    outputs(pair, poses(1))
    assert inspect(pair, 1)["count"] == 1
    for limit in (True, 0, 1.0):
        with pytest.raises(ValueError):
            inspect(pair, limit)
    expected = pin(pair[0])
    pair[0].write_bytes(b"wrong bytes")
    with pytest.raises(ValueError, match="digest"):
        check(*pair, ligand_sha256=expected, num_pose=1)


def test_one_molecule_index_and_ownership(pair):
    outputs(pair, poses())
    with closing(sqlite3.connect(pair[0])) as db:
        db.executescript("""
            CREATE TABLE ud2_molecules(molecule_id INTEGER, atom_offset INTEGER, natom INTEGER);
            INSERT INTO ud2_molecules VALUES (3,0,2);
            ALTER TABLE ud2_metadata ADD COLUMN molecule_id INTEGER DEFAULT 3;
            ALTER TABLE ud2_atom_props ADD COLUMN molecule_id INTEGER DEFAULT 3;
            ALTER TABLE ud2_formal_charges ADD COLUMN molecule_id INTEGER DEFAULT 3;
        """)
        assert inspect(pair)["count"] == 2
        for table in ("ud2_metadata", "ud2_atom_props", "ud2_formal_charges"):
            db.executescript(f"UPDATE {table} SET molecule_id=4")
            with pytest.raises(ValueError):
                inspect(pair)
            db.executescript(f"UPDATE {table} SET molecule_id=3")


def test_aromatic_order_and_explicit_hydrogen(pair):
    # Keep explicit H and the non-kekulized aromatic bonds from the writer.
    with closing(sqlite3.connect(pair[0])) as db:
        db.executescript("""
            DELETE FROM ud2_formal_charges;
            DELETE FROM bond;
            DELETE FROM particle;
            DELETE FROM ud2_atom_props;
        """)
        for i in range(7):
            db.execute("INSERT INTO particle VALUES (?,?,0,0,0,0)", (i, 6 if i < 6 else 1))
            db.execute("INSERT INTO ud2_atom_props VALUES (?,?)", (i, 2 if i < 6 else 0))
            if i < 6:
                db.execute("INSERT INTO bond VALUES (?,?,4)", (i, (i+1) % 6))
        db.execute("INSERT INTO bond VALUES (0,6,1)")
        db.commit()
    outputs(pair, poses(smiles="c1ccccc1"))
    with pytest.raises(ValueError):
        inspect(pair)
    outputs(pair, poses(smiles="c1(ccccc1)[H]"))
    assert inspect(pair)["count"] == 2


def test_same_graph_and_title_different_vina_type(pair):
    outputs(pair, poses())
    assert inspect(pair, 3)["count"] == 2  # num_pose is only a ceiling
    with closing(sqlite3.connect(pair[0])) as db:
        db.executescript("UPDATE ud2_atom_props SET vina_type=1 WHERE atom_id=0")
    with pytest.raises(ValueError, match="ud2_heavy_type"):
        inspect(pair)


@pytest.mark.parametrize("key,value", [
    ("ud2_heavy_type", "4.0000 2.0000"), ("ud2_heavy_class", "0.0000 0.5000"),
    ("ud2_heavy_class", "0.0000 1.0000"), ("ud2_n_class", "1.000"),
    ("ud2_heavy_polar", "0.0000 inf"), ("ud2_heavy_apolar", "nan 0.0000"),
    ("ud2_heavy_hbond", "0.0000 -0.0001"), ("ud2_heavy_polar", "0.0000"),
    ("ud2_heavy_apolar", "0.0000 0.0000 0.0000"), ("ud2_heavy_hbond", "0.0000 1.000"),
    ("ud2_heavy_hbond", "0.0000 " + "9" * 320 + ".0000"),
    *((f"ud2_heavy_{k}", None) for k in ("type", "class", "apolar", "polar", "hbond")),
])
def test_both_files_have_bad_heavy_details_at_last_pose(pair, key, value):
    outputs(pair, poses(fault=(key, value)))
    with pytest.raises(ValueError, match="ud2_heavy|ud2_n_class"):
        inspect(pair)


def test_heavy_class_is_fixed_but_contacts_may_change(pair):
    # Keep the number of polar sites fixed. Swapping their locations is observable.
    with closing(sqlite3.connect(pair[0])) as db:
        db.executescript("UPDATE ud2_atom_props SET vina_type=3 WHERE atom_id=0")
    changes = {"ud2_heavy_polar": "0.2500 0.3750", "ud2_heavy_hbond": "1.0000 3.0000"}
    outputs(pair, poses(polar_first=True, fault=changes))
    assert inspect(pair)["count"] == 2
    outputs(pair, poses(polar_first=True, fault={**changes, "ud2_heavy_class": "0.0000 1.0000"}))
    with pytest.raises(ValueError, match="ud2_heavy_class"):
        inspect(pair)


@pytest.mark.parametrize("fault", [("vina_pose_score", "-4.000"), ("vina_intra_inter", "-3.003"),
                                    ("ud2_bias_energy", "0.000"), ("ff_total_energy", "nan")])
def test_ordinary_screen_without_decomposition(pair, fault):
    outputs(pair, poses(fault=fault))
    with pytest.raises(ValueError):
        inspect(pair)


@pytest.mark.parametrize("decomp", [True, False])
def test_static_force_field_scoring_without_minimization(pair, decomp):
    outputs(pair, poses(ff_rows=(0, 1), decomp=decomp))
    result = inspect(pair)
    assert [row["ff_total_energy"] for row in result["poses"]] == [-2., -2.]
    assert [row["ud2_ff_torsion_offset"] for row in result["poses"]] == [-.5, -.5]


@pytest.mark.parametrize("fault", [
    ("ff_total_energy", None), ("ff_interaction_energy", None), ("ff_intra_ligand_energy", "nan"),
    ("ud2_ff_torsion_offset", None), ("ud2_ff_total_dms_torsion", "-inf"),
    ("ff_interaction_energy", "-3.002"), ("ud2_ff_total_dms_torsion", "-1.503"),
    ("atom_ff_angle", None), ("atom_ff_inter_lj", "-1.0000"),
    ("atom_ff_total", "-1.0000 inf"), ("atom_ff_bond", "0.0000 0.0100"),
    ("ud2_bias_energy", "0.000"), ("opt_ff_vina_affinity_score", "-3.000"),
    ("ff_minimize_steps", "0"), ("ff_minimize_gradient_norm", "0.00"),
    ("ff_minimize_status", "bond length limit"),
])
def test_static_force_field_rejects_incomplete_scores_and_relaxation(pair, fault):
    outputs(pair, poses(ff_rows=(0, 1), decomp=True, fault=fault))
    with pytest.raises(ValueError):
        inspect(pair)


@pytest.mark.parametrize("rows", [(0,), (1,)])
def test_all_poses_of_one_ligand_share_force_field_availability(pair, rows):
    outputs(pair, poses(ff_rows=rows))
    with pytest.raises(ValueError):
        inspect(pair)


@pytest.mark.parametrize("field", ["ud2_ff_torsion_offset", "atom_ff_total"])
def test_orphan_force_field_tags_are_not_a_vina_only_screen(pair, field):
    outputs(pair, poses(fault=(field, "0.000")))
    with pytest.raises(ValueError):
        inspect(pair)


def test_static_checks_across_atoms_and_poses(pair):
    # Individual energy identities hold, but the supposedly fixed offset changed.
    changes = dict(ud2_ff_torsion_offset="-0.300", ud2_ff_total_dms_torsion="-1.700")
    outputs(pair, poses(ff_rows=(0, 1), fault=changes))
    with pytest.raises(ValueError, match="offset changed"):
        inspect(pair)
    # Every atom balances locally, but their sum differs from the recorded total.
    changes = dict(atom_ff_total="-1.0000 -0.9900", atom_ff_torsion="0.0000 1.0100")
    outputs(pair, poses(ff_rows=(0, 1), decomp=True, fault=changes))
    with pytest.raises(ValueError, match="force-field decomposition"):
        inspect(pair)


def test_static_totals_need_room_for_decimal_rounding(pair):
    changes = dict(ff_interaction_energy="-3.001", ud2_ff_total_dms_torsion="-1.501")
    outputs(pair, poses(ff_rows=(0, 1), fault=changes))
    assert inspect(pair)["count"] == 2
