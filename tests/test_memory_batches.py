"""File boundaries determine default local steps and must use strict integer MiB accounting."""
from types import SimpleNamespace

import pytest

from ud2.dms import Atom, Molecule, load
from ud2.runner import chunks
from ud2.batching import batches, capacity, ligand_bytes, receptor_count


def size(n, d, rotated, ranges, pairs, e):
    # Count each of the eight buffers independently of the simplified expression.
    pose = e * (48 + (3*n + d)*4)
    topology = 56 + (n + 6*d + rotated)*4 + ranges*8
    vina = 216 + (2*pairs + n)*4 + pairs*4
    gradients = 6*e*(40 + 4*d)
    hessian = e*(8 + 4*sum(range(1, 8+d)))
    forces = e*(8 + 3*n*4)
    cluster = e*12 + (e*(e-1)//2)*8
    return pose + topology + vina + 4*pose + gradients + hessian + forces + cluster


def chain(n):
    mol = Molecule(0, 0, n, "straight")
    mol.atoms = [Atom(6, (0., 0., 0.), 0., 2)] * n
    mol.bonds = [(i, i+1, 1) for i in range(n-1)]
    mol.roots = list(range(n))
    return mol


def test_split_before_equality_and_recompute_local_steps():
    ligands = [chain(4), chain(41), chain(10), chain(5)]
    a, b, c = (size(n, 0, 0, 0, 200*n, 3) for n in (4, 10, 5))
    # Use an out-of-order second size class small enough to fit at the boundary.
    ligands[1].atoms[1:] = [Atom(1, (0., 0., 0.), 0., 0)] * 40
    cfg = SimpleNamespace(local=-1, ncpu=1, chains=3)
    out = list(batches(ligands, 200, 3, a+b))
    assert out == [[0], [2], [3], [1]]
    assert [next(chunks(ids, ligands, cfg))[1] for ids in out] == [9, 11, 10, 22]
    assert list(batches(ligands, 200, 3, a+b+1)) == [[0, 2], [3], [1]]
    assert list(batches(ligands, 200, 3, a+b+c+1)) == [[0, 2, 3], [1]]
    with pytest.raises(ValueError, match="ligand 0 .*budget"):
        list(batches(ligands[:1], 200, 3, a))


def test_host_flooring_and_padded_binary32_box():
    mib = 1 << 20
    assert capacity(101*mib - 1, 65531) == 85*mib
    assert capacity(101*mib - 1, 65532) == 84*mib
    grid = {f"{k}_{a}": v for k, v in (("size", 4.), ("center", 1.)) for a in "xyz"}
    rec = chain(6)
    rec.atoms = [Atom(6, p, 0., 2) for p in ((-9, -9, -9), (11, 11, 11),
                 (0, 11.0000001, 0), (0, 0, -9.000001), (11.000001, 0, 0))]
    rec.atoms.append(Atom(1, (0, 0, 0), 0., 0))
    assert receptor_count(rec, grid) == 3


def test_bond_paths_only_without_explicit_exclusions():
    lig = chain(6)
    lig.roots = [0, 1]
    assert ligand_bytes(lig, 0, 1) == size(6, 0, 0, 0, 3, 1)
    lig.exclusions = {(0, 5)}
    assert ligand_bytes(lig, 0, 1) == size(6, 0, 0, 0, 13, 1)


@pytest.mark.parametrize("name,n,h,d,r,q,intra", [
    ("3DD0_ligand", 25, 16, 4, 22, 13, 43),
    ("CHEMBL191003_e2e", 39, 27, 5, 74, 15, 227),
])
def test_real_dms_pair_and_rotor_accounting(upstream, name, n, h, d, r, q, intra):
    lig, = load(upstream / "unidock/unidock_engine/test/data/hrotor" / (name + ".dms"))
    for e in (1, 128, 512, 32768):
        expected = size(n, d, r, q, 2345*h + intra, e)
        assert ligand_bytes(lig, 2345, e) == expected
        assert list(batches([lig]*2, 2345, e, 2*expected)) == [[0], [1]]
        assert list(batches([lig]*2, 2345, e, 2*expected+1)) == [[0, 1]]
