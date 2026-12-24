from dataclasses import replace
import io
from types import SimpleNamespace

from ud2.config import resolve
from ud2.dms import Atom, Molecule, Torsion, load
from ud2.protocol import write_molecule
from ud2.batching import groups, search_torsions
from ud2.runner import chunks


def config():
    return resolve(dict(Inputs=dict(ligand_dms_full="ligand", receptor_dms_full="rec"),
                        Outputs=dict(dir="out"),
                        Settings=dict(center_x=1, center_y=2, center_z=3, size_x=10, size_y=10, size_z=10)))


def molecule(size, torsions):
    heavy = Torsion((0, 1, 2, 3), 0.0, (2, 3))
    return SimpleNamespace(size=size, atoms=[SimpleNamespace(kind=2)] * 4,
                           torsions=dict.fromkeys(range(torsions), heavy))


def test_force_field_only_torsion_does_not_move_a_ligand_to_the_next_file():
    lig = Molecule(0, 0, 12, "alcohol")
    lig.atoms = [Atom(6, (0., 0., 0.), 0., 2) for _ in range(10)]
    lig.atoms.extend([Atom(8, (0., 0., 0.), 0., 11), Atom(1, (0., 0., 0.), 0., 0)])
    for i in range(9):
        lig.torsions[i] = Torsion((i, i+1, i+2, i+3), 0., tuple(range(i+2, 12)))
    boundary = [molecule(40, 8), lig, molecule(40, 9)]
    assert groups(boundary) == [[0, 1], [2]]
    assert len(lig.torsions) == 9
    for kind in (5, 7, 20):
        lig.atoms[10].kind = kind
        assert groups(boundary) == [[0], [1, 2]]
    lig.atoms[10].kind = 9
    for mobile in ((10,), (11,), (9, 10, 11), (10, 11, 8)):
        lig.torsions[8].mobile = mobile
        assert groups(boundary) == [[0], [1, 2]]


def test_search_and_force_field_counts_on_hydrogen_rotor_fixtures(upstream):
    root = upstream / "unidock/unidock_engine/test/data/hrotor"
    for file, active, withheld in (
        ("3DD0_ligand.dms", 4, []),
        ("CHEMBL191003_e2e.dms", 5, [(0, 27, 28), (10, 32, 33)]),
    ):
        mol, = load(root / file)
        kept = list(search_torsions(mol))
        assert len(kept) == active
        assert [t.mobile for t in mol.torsions.values() if t not in kept] == withheld
        data = io.StringIO()
        write_molecule(data, mol)
        assert int(data.getvalue().split()[2]) == active + len(withheld)


def test_all_thresholds_and_overflow_are_stable():
    lig = [molecule(161, 0), molecule(1, 33), molecule(1, 0)]
    for i in range(1, 5):
        lig.extend([molecule(40*i, 8*i), molecule(40*i + 1, 0), molecule(1, 8*i + 1)])
    assert groups(lig) == [[2, 3], [4, 5, 6], [7, 8, 9], [10, 11, 12], [0, 1, 13, 14]]
    assert groups([molecule(100, 0), molecule(79, 1)]) == [[1], [0]]


def test_per_class_and_explicit_optimization_budgets():
    cfg = replace(config(), ncpu=3)
    lig = [molecule(20, 0)]*200 + [molecule(70, 7), molecule(40, 2)]
    small, medium = groups(lig)
    jobs = list(chunks(small, lig, cfg))
    assert [i for ids, _, _ in jobs for i in ids] == small
    assert [len(ids) for ids, _, _ in jobs] == [64, 64, 64, 9]
    assert {(budget, threads) for _, budget, threads in jobs} == {(21, 1)}
    assert list(chunks(medium, lig, cfg)) == [([200], 31, 3)]
    assert list(chunks(medium, lig, replace(cfg, local=0, chains=1))) == [([200], 0, 1)]


def test_reordered_ligands_keep_original_cluster_lists_and_random_indices():
    cfg = replace(config(), cluster=[[2, 3], [1], [], [2], [4, 0]])
    buf = io.StringIO()
    cfg.header(buf, [1, 4], [molecule(2, 0), molecule(5, 0)], 7)
    fields = buf.getvalue().split()
    assert fields[0] == "DOCK3"
    assert list(map(int, fields[-7:])) == [1, 1, 1, 4, 2, 4, 0]
