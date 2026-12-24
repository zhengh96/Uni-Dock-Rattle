"""Independent fixtures for the ordered Cartesian contact specification."""
import math
from struct import pack, unpack

import pytest

from bench.cartesian_enumeration import (
    Contacts, check_report, exact_contacts, fixtures, inside, internal_pairs,
)
from ud2.batching import _intra
from ud2.dms import Atom, Molecule


def case(name):
    return next(item for item in fixtures() if item.name == name)


def test_binary32_grid_can_skip_even_a_rounded_interior_pair():
    # Pinned CPU, default unit refinement, round-to-nearest-even at each operation.
    def f(x):
        return unpack("=f", pack("=f", x))[0]

    data = case("binary32-cell-skip")
    anchor, q = (a.xyz[0] for a in data.receptor.atoms)
    p = data.ligand.atoms[0].xyz[0]
    assert all(f(x) == x for x in (anchor, q, p))
    origin = f(anchor - 8)
    nx = math.ceil(f(f(q - anchor) / 8)) + 2
    assert (origin, nx) == (-32, 6)
    assert (int(f(f(p - origin) / 8)), int(f(f(q - origin) / 8))) == (3, 5)
    dx = f(q - p)
    assert dx == 8 - 2**-21 and f(dx * dx) < 64
    assert exact_contacts(data.pocket, data.receptor, data.ligand).inter == ((0, 1),)


def test_subtraction_rounding_is_not_an_exact_contact_test():
    data = case("dyadic-shell")
    p = data.ligand.atoms[0].xyz
    assert all((p[0] - atom.xyz[0]) ** 2 == 64 for atom in data.receptor.atoms[:5])
    assert exact_contacts(data.pocket, data.receptor, data.ligand) == Contacts(
        (0, 1, 2, 3, 4), (), ((0, 1), (0, 3), (0, 4)), (),
    )
    other = case("rounded-false-positive")
    p = other.ligand.atoms[0].xyz
    q = other.receptor.atoms[0].xyz
    d = [x - y for x, y in zip(p, q, strict=True)]
    assert (d[0]*d[0] + d[1]*d[1]) + d[2]*d[2] < 64
    assert not inside(p, q)
    nested = case("intra-shell")
    strict = exact_contacts(nested.pocket, nested.receptor, nested.ligand)
    assert strict.pairs == ((0, 4),)
    assert strict.intra == ((0, 4),)


def test_single_intraligand_clash_exercises_repulsion_and_both_writers():
    from bench.cartesian_enumeration import check_values, hydro_reference

    data = case("intra-clash")
    contacts = exact_contacts(data.pocket, data.receptor, data.ligand)
    assert contacts.inter == ()
    assert contacts.pairs == contacts.intra == ((0, 4),)
    expected = hydro_reference(data)
    assert 0 < expected[0] < 10
    assert expected[4:13] == (0.,) * 9
    assert expected[1:4] == tuple(-x for x in expected[13:])
    for slot in (0, 1, 2, 3, 13, 14, 15):
        assert abs(expected[slot]) > .01
        with pytest.raises(ValueError, match="Cartesian field"):
            check_values(data, (*expected[:slot], 0., *expected[slot+1:]))


def test_static_box_limits_full_scan_even_if_ligand_can_leave():
    data = case("cropped")
    p = data.ligand.atoms[0].xyz
    assert sum(a.xyz[0] for a in data.ligand.atoms) == 0
    assert all(inside(p, a.xyz) for a in data.receptor.atoms)
    assert exact_contacts(data.pocket, data.receptor, data.ligand) == Contacts(
        (0,), (), ((0, 0),), (),
    )


def test_nested_axes_count_once_and_explicit_exclusions_replace_short_paths():
    data = case("nested")
    mol = data.ligand
    expected = ((0, 4), (0, 5), (0, 6), (1, 5), (1, 6), (2, 6))
    assert internal_pairs(mol) == expected
    assert exact_contacts(data.pocket, data.receptor, mol).intra == (
        (0, 4), (0, 5), (1, 5), (1, 6), (2, 6),
    )
    # Axis 3 is fixed under both rotations. Pair (0,5) spans both.
    explicit = case("explicit").ligand
    assert internal_pairs(explicit) == (
        (0, 5), (0, 6), (1, 4), (1, 5), (1, 6), (2, 5), (2, 6),
    )
    assert internal_pairs(case("hydrogen").ligand) == ((0, 4), (0, 5), (1, 5))


def test_root_data_missing_changes_legacy_fragment_membership():
    # The only vertices at >3 bonds are 0 and 4. RD3 transmits no roots.
    atoms = [Atom(6, (float(i), 0., 0.), 0., 2) for i in range(5)]
    mol = Molecule(0, 0, 5, "rigid", atoms=atoms, bonds=[(i, i+1, 1) for i in range(4)])
    assert _intra(mol) == 1
    assert internal_pairs(mol) == ()
    mol.roots = list(range(5))
    assert _intra(mol) == 0
    assert internal_pairs(mol) == ()


@pytest.mark.parametrize("bad", [(math.inf, 0., 0.), (math.nan, 0., 0.), (0., 0.)])
def test_invalid_points_are_outside_the_domain(bad):
    with pytest.raises(ValueError):
        inside(bad, (0., 0., 0.))


def test_trace_checks_multiplicity_order_grid_status_and_final_evaluation():
    data = case("dyadic-shell")
    valid = ("grid 1\nheavy 0 1 2 3 4\npairs\nlookup 1\n"
             "inter 0 1 0 3 0 4\nintra\nequal\nvalues 4611686018427387904 0 0 0\n")
    # Synthetic parser fixture only, independent energy evaluation is separate.
    assert check_report(data, valid) == (2., 0., 0., 0.)
    for original, corrupt in [
        ("0 1 0 3 0 4", "0 1 0 3 0 4 0 1"),
        ("0 1 0 3 0 4", "0 1 0 4"),
        ("0 1 0 3 0 4", "0 3 0 1 0 4"),
        ("0 1 0 3 0 4", "0 1 0 3 0 2"),
        ("grid 1", "grid 0"), ("lookup 1", "lookup 0"),
        ("pairs\n", "pairs 0 1\n"), ("equal\n", ""),
        ("4611686018427387904", "18446744073709551616"),
        ("4611686018427387904", "9218868437227405312"),
        ("4611686018427387904", "9221120237041090560"),
        ("4611686018427387904", "-1"),
        ("values 4611686018427387904", "values"),
        ("values 4611686018427387904", "values 0 0"),
    ]:
        with pytest.raises(ValueError):
            check_report(data, valid.replace(original, corrupt))


def test_empty_neighbours_need_distinct_ligand_rows(monkeypatch):
    from bench import cartesian_enumeration as enum
    from subprocess import CompletedProcess

    data = case("empty-rows")
    assert exact_contacts(data.pocket, data.receptor, data.ligand) == Contacts((0,), (), (), ())
    old = ("grid 1\nheavy 0\npairs\nlookup 1 1\ninter\nintra\nequal\n"
           "values 0 0 0 0 0 0 0 0 0 0\n")
    # The legacy projection is identical when atom 0 is repeated instead of 2.
    assert check_report(data, old) == (0.,) * 10
    first = "row 0 1 0 0 0 0\n"
    last = "row 2 1 0 0 0 0\n"
    header = "rows 1 2\n"
    trace = header + first + last
    monkeypatch.setattr(enum.subprocess, "run",
                        lambda *args, **kwargs: CompletedProcess(args, 0, old, trace))
    assert enum.run_probe(__file__, data) == (0.,) * 10
    for trace in ("", header + first * 2, header + last + first,
                  header + first, header + first + last * 2,
                  header + first + "row 1 1 0 0 0 0\n",
                  header + first + "row 2 0 0 0 0 0\n",
                  header + first + f"row 2 1 0 {2**63} 0 0\n"):
        with pytest.raises(ValueError, match="row"):
            enum.run_probe(__file__, data)


def test_row_observations_retain_ordered_wall_energy_and_axes():
    from bench.cartesian_enumeration import check_rows
    from bench.check_alignment import word

    data = case("query-fallback")
    data.ligand.atoms[0].xyz = (-25., 18., 16.)
    # Box [-16,16]^3. First row uses the fallback. A coordinate on
    # the high face contributes positive zero to the subgradient.
    header = "rows 1 2\n"
    values = (110., -10., 10., 0.)
    last = f"row 1 1 {word(10.)} {word(10.)} 0 0\n"

    def trace(words):
        return header + "row 0 0 " + " ".join(str(word(x)) for x in words) + "\n" + last

    check_rows(data, trace(values))
    for i in range(4):
        for wrong in (math.nextafter(values[i], math.inf), math.inf, math.nan):
            with pytest.raises(ValueError, match="row"):
                check_rows(data, trace((*values[:i], wrong, *values[i+1:])))


def test_mixed_receptor_marks_and_nonflat_derivatives():
    from bench.cartesian_enumeration import check_values, hydro_reference

    data = case("mixed-roles")
    assert not data.angular
    assert exact_contacts(data.pocket, data.receptor, data.ligand).inter == ((0, 0), (0, 1), (1, 0))
    wanted = hydro_reference(data)
    assert wanted[1] and wanted[4]
    # Type 8 keeps the oxygen element and 1.7 Å radius of type 10.
    # Losing only the acceptor mark must leave the carbon row unchanged.
    data.receptor.atoms[1].kind = 8
    control = case("mixed-no-acceptor")
    assert (control.ligand, control.receptor) == (data.ligand, data.receptor)
    stripped = hydro_reference(data)
    assert stripped[0] > wanted[0] and stripped[1] != wanted[1]
    assert stripped[4:] == wanted[4:]
    with pytest.raises(ValueError, match="Cartesian field"):
        check_values(data, wanted)
    # Keep pair IDs and coordinates fixed. A carbon at slot 1 loses the
    # N-O hydrogen bond while the ligand carbon still contacts slot 0.
    data.receptor.atoms[1] = Atom(6, data.receptor.atoms[1].xyz, 0., 2)
    with pytest.raises(ValueError, match="Cartesian field"):
        check_values(data, wanted)


def test_integer_coordinate_is_measured_after_binary64_conversion():
    assert not inside((2**53+1, 0, 0), (2**53+8, 0, 0))


def test_gaussian_reference_rejects_shared_failures():
    from bench.cartesian_enumeration import check_values
    for values in ((0., 0., 0., 0.), (-0.002897, 0., 0., 0.)):
        with pytest.raises(ValueError):
            check_values(case("gaussian"), values)


def test_receptor_clipping_uses_represented_coordinates():
    data = case("gaussian")
    c = 2**53
    data.pocket.update(center_x=c, size_x=16.)
    data.receptor.atoms[0].xyz = (c+17, 0., 0.)
    assert exact_contacts(data.pocket, data.receptor, data.ligand).heavy == (0,)


@pytest.mark.parametrize(("name", "index"), [("oblique", 0), ("nested", 5)])
def test_reject_lost_transverse_gradient(name, index):
    from bench.cartesian_enumeration import hydro_reference, check_values
    data = case(name)
    truth = hydro_reference(data)
    for axis in (1, 2):
        values = list(truth)
        values[1 + 3*index + axis] = 0.
        with pytest.raises(ValueError, match="Cartesian field"):
            check_values(data, values)


def test_wall_write_keeps_original_index_after_a_masked_site():
    from bench.cartesian_enumeration import check_values

    masked = case("masked-wall")
    assert masked.grid is False and masked.lookup == (False,)
    assert [atom.kind for atom in masked.ligand.atoms] == [0, 2]
    assert exact_contacts(masked.pocket, masked.receptor, masked.ligand) == Contacts((), (), (), ())
    check_values(masked, (10., 0., 0., 0., 10., 0., 0.))
    with pytest.raises(ValueError):
        check_values(masked, (10., 10., 0., 0., 0., 0., 0.))
