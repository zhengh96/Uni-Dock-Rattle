"""RR-15 concerns the direction argument before weighting and accumulation."""
import math

import pytest

from bench.cartesian_enumeration import exact_contacts


def test_two_external_hits_and_one_carbon_control():
    from bench.cone_limit import case

    for control in (False, True):
        data = case(2e-6, control)
        mol = data.ligand
        assert data.angular and [a.kind for a in data.receptor.atoms] == [10]
        assert [a.kind for a in mol.atoms] == ([3] if control else [9, 3])
        assert mol.bonds == ([] if control else [(0, 1, 1)])
        contacts = exact_contacts(data.pocket, data.receptor, mol)
        assert contacts.inter == (((0, 0),) if control else ((0, 0), (1, 0)))
        assert not contacts.intra


def test_length_guard_and_regular_control():
    from bench.cone_limit import reference

    for length in (5e-7, math.nextafter(1e-6, 0.)):
        ref = reference(length)
        assert ref.weight == ref.donor == ref.attached == 0.
    for length in (1e-6, math.nextafter(1e-6, math.inf), 2e-6):
        ref = reference(length)
        assert 0 < ref.weight < 1 and ref.donor < -2**24 < 2**24 < ref.attached
    normal = reference(1.4)
    assert 0 < normal.weight < 1 and abs(normal.donor) < 100 and 0 < normal.attached < 100


def test_reject_lost_attachment_and_incorrect_control():
    from bench.cone_limit import check, reference

    ref = reference(2e-6)
    assert max(abs(ref.dy), abs(ref.xy)) < 2**24
    assert ref.angular == pytest.approx(-.386064, abs=1e-6)
    # Synthetic projections for the checker. The actual probe supplies full rows.
    full = (ref.energy, ref.dy, ref.xy)
    carbon = (ref.carbon_energy, ref.carbon_y)
    observed = check(2e-6, full, carbon)
    assert observed["inferred_weight_dy"] < -2**24
    assert observed["inferred_weight_xy"] > 2**24
    with pytest.raises(ValueError):
        check(2e-6, (*full[:2], ref.carbon_y), carbon)
    with pytest.raises(ValueError):
        check(2e-6, full, (ref.carbon_energy, 0.))
