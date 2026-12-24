"""Receptor indexing must agree with the padded planes in the RD3 request."""

from io import StringIO
import math

import pytest

from ud2.dms import Atom, InconsistentTypes, Molecule, load
from ud2.output import residue_layout
from ud2.protocol import write_batch


@pytest.mark.parametrize("axis", range(3))
@pytest.mark.parametrize("center, low, high", [
    (-13.587, -36.587, 9.413),
    (13.587, -9.413, 36.587),
])
def test_plane_and_immediate_neighbors(axis, center, low, high):
    grid = {f"size_{k}": 30 for k in "xyz"}
    grid.update({f"center_{k}": center if i == axis else 0.0 for i, k in enumerate("xyz")})
    points = (math.nextafter(low, -math.inf), low, math.nextafter(low, high),
              math.nextafter(high, low), high, math.nextafter(high, math.inf))
    atoms = []
    for i, x in enumerate(points):
        xyz = tuple(x if j == axis else 0.0 for j in range(3))
        atoms.append(Atom(6, xyz, 0.0, 2, residue=("ALA", i, "A")))
    atoms.append(Atom(1, atoms[1].xyz, 0.0, 0, residue=("GLY", 6, "A")))
    rec = Molecule(0, 0, len(atoms), "", atoms=atoms)

    request = StringIO()
    write_batch(request, grid, rec, [], angular=False)
    header = request.getvalue().splitlines()[0].split()
    assert float(header[1 + axis]) - 8 == low
    assert float(header[4 + axis]) + 8 == high
    labels, index = residue_layout(rec, grid)
    assert set(index) == {1, 2, 3, 4}
    assert labels == ["A:ALA:1", "A:ALA:2", "A:ALA:3", "A:ALA:4"]


def test_tyk2_decomposition_keeps_receptor_atom_on_lower_plane(tyk2):
    # Legacy Vina types are retained solely for this compatibility fixture.
    with pytest.warns(InconsistentTypes, match="Preserving explicit"):
        rec, = load(tyk2 / "receptor_enriched.dms", receptor=True, strict=False)
    grid = dict(center_x=-4.5569, center_y=25.1376, center_z=-13.587,
                size_x=30, size_y=30, size_z=30)
    labels, index = residue_layout(rec, grid)
    assert rec.atoms[387].xyz[2] == -36.587
    assert labels[index[387]] == "A:SER:23"
    assert (len(index), len(labels)) == (1647, 227)
