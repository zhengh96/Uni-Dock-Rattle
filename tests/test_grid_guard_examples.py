"""Absolute-coordinate and lattice-margin witnesses for indexed RD3 lookups."""
from fractions import Fraction
from io import StringIO

import pytest

from bench import cartesian_enumeration as enum
from ud2.protocol import write_batch


def guard(name):
    cases = {case.name: case for case in enum.grid_guard_cases()}
    assert set(cases) == {"translated-grid", "rr12-margin"}
    assert set(cases).isdisjoint(case.name for case in enum.fixtures())
    case = cases[name]
    assert case.grid and case.lookup == (True,)
    assert enum.exact_contacts(case.pocket, case.receptor, case.ligand) == enum.Contacts(
        (0,), (), ((0, 0),), (),
    )
    stream = StringIO()
    write_batch(stream, case.pocket, case.receptor, [case.ligand])
    bounds = tuple(map(float, stream.getvalue().splitlines()[0].split()[1:7]))
    return case, bounds


def test_absolute_guard_loses_a_valid_indexed_query():
    case, bounds = guard("translated-grid")
    assert bounds == (19999.,) * 3 + (20001.,) * 3
    for mol in (case.receptor, case.ligand):
        xyz = mol.atoms[0].xyz
        assert all(19999. <= v <= 20001. for v in xyz)
        assert not all(abs(v) <= 16384. for v in xyz)
    # Synthetic trace mutation. A full scan could recover the same pair.
    with pytest.raises(ValueError, match="lookup mismatch"):
        enum.check_report(case, "grid 1\nheavy 0\npairs\nlookup 0\ninter 0 0\nintra\nequal\nvalues 0 0 0 0\n")


def test_one_tick_breaks_the_axis_bound_and_only_the_combined_change_drops_this_pair():
    case, bounds = guard("rr12-margin")
    assert bounds == (-2136., 8., 8., 9.001071499999625, 12., 12.)
    origin = tuple(v - 8. for v in bounds[:3])
    assert origin == (-2144., 0., 0.)
    p, r = (mol.atoms[0].xyz for mol in (case.ligand, case.receptor))
    square = sum((Fraction(x) - Fraction(y))**2 for x, y in zip(p, r, strict=True))
    assert 64 - square == Fraction(170749177790393319, 2**96) > 0

    def ticks(point):
        scaled = [(x-o) * 1_000_000. for x, o in zip(point, origin, strict=True)]
        assert all(0 <= v <= 2**32 - 1 for v in scaled)
        return tuple(int(v + .5) for v in scaled)

    # Measure to the inclusive integer endpoints, independently of the
    # implementation based on distance to the cell centre.
    width = 2_000_001
    distances = []
    for query, site in zip(ticks(p), ticks(r), strict=True):
        assert abs(query // width - site // width) <= 4
        low = query // width * width
        distances.append(max(low - site, 0, site - (low + width - 1)))
    assert distances == [8_000_001, 3, 2]
    radius = 8_000_000
    assert sum(max(0, d-2)**2 for d in distances) < (radius+1)**2
    one_tick = sum(max(0, d-1)**2 for d in distances)
    exact_x = abs(Fraction(p[0]) - Fraction(r[0])) * 1_000_000
    assert distances[0] - 2 <= exact_x < distances[0] - 1
    # One tick alone still admits this pair under the production raster.
    assert one_tick < (radius+1)**2
    # The simultaneous change to a strict R² + 5 threshold loses it at equality.
    assert one_tick == radius**2 + 5
    # An omitted contact in a synthetic trace must be detected independently.
    with pytest.raises(ValueError, match="inter mismatch"):
        enum.check_report(case, "grid 1\nheavy 0\npairs\nlookup 1\ninter\nintra\nequal\nvalues 0 0 0 0\n")
