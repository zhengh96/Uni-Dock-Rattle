"""Synthetic controls for the exposed one-plane diagnostic."""

from dataclasses import replace
import math

import pytest

from ud2.dms import Atom


def atom(z, kind=2):
    return Atom(6, (-4.5569, 25.1376, z), 0., kind)


def test_rosters_compare_ids_and_two_precisions():
    from bench.crop_replay import roster, verify_rosters

    atoms = [atom(-15.)] * 387 + [atom(-36.587), atom(-12., 0), atom(-12.)]
    lists = verify_rosters(atoms)
    assert lists["edge64"] == [*range(388), 389]
    assert lists["edge32"] == [*range(387), 389]
    assert lists["edge64"] == roster(atoms, -13.587, 64)
    assert lists["edge32"] == roster(atoms, -13.587, 32)
    # A second crossing prevents attribution even if a ligand never reaches it.
    with pytest.raises(ValueError, match="roster"):
        verify_rosters(atoms + [atom(-36.587)])
    atoms[0], atoms[387] = atoms[387], atoms[0]
    with pytest.raises(ValueError, match="roster"):
        verify_rosters(atoms)


def test_one_word_intervention_is_invisible_at_single_precision():
    from bench.crop_replay import variant, roster

    atoms = [atom(-15.)] * 387 + [atom(-36.587), atom(-15.)]
    for sign in (-1, 1):
        changed = variant(atoms, sign)
        assert changed[:387] == atoms[:387] and changed[388:] == atoms[388:]
        x, y, z = atoms[387].xyz
        assert changed[387] == replace(atoms[387], xyz=(x, y, math.nextafter(z, sign*math.inf)))
        assert (387 in roster(changed, -13.587, 64)) == (sign == 1)
        assert 387 not in roster(changed, -13.587, 32)
    assert atoms[387].xyz[2] == -36.587


def test_independent_gaussians_strict_distance_and_type_zero():
    from bench.crop_replay import gaussians

    inside = math.nextafter(8., 0.)
    ids, g1, g2 = gaussians(atom(0.), [atom(8.), atom(6.8), atom(2., 0), atom(inside)])
    assert ids == [1, 3]
    assert math.isclose(g1, -0.041677 * (math.exp(-36) + math.exp(-4*4.2**2)), rel_tol=1e-13)
    assert math.isclose(g2, -0.002722 * (1 + math.exp(-0.36)), rel_tol=1e-13)


def row(g2, polar=0.):
    return (g2+polar, 0., g2, 0., 0., 0., 0., 0., polar)


def test_credit_redistribution_is_not_a_pairwise_gaussian():
    from bench.crop_replay import account

    retained = {8: row(-.25, -.03), 387: row(-.125, -.02)}
    dropped = {8: row(-.25, -.04)}
    result = account(retained, retained, dropped, (0., -.125))
    assert result["others"]["polar_env"] == pytest.approx(.01)
    assert result["residual_after_gauss2"] == pytest.approx(-.01)
    assert not result["gauss2_only"]
    assert account({387: row(-.125)}, {387: row(-.125)}, {}, (0., -.125))["gauss2_only"]


@pytest.mark.parametrize("fault", ["retained", "inward", "outward", "gaussian", "nonfinite"])
def test_misleading_total_cannot_hide_changed_rows(fault):
    from bench.crop_replay import account

    retained = {8: row(-.25), 387: row(-.125)}
    inward, outward = dict(retained), {8: row(-.25)}
    expected = (0., -.125)
    if fault == "retained":
        retained[10] = retained.pop(387)
    elif fault == "inward":
        inward[8], inward[387] = inward[387], inward[8]
    elif fault == "outward":
        outward[387] = outward.pop(8)
    elif fault == "gaussian":
        expected = (-.125, 0.)
    else:
        inward[8] = row(float("nan"))
    with pytest.raises(ValueError):
        account(retained, inward, outward, expected)


def test_response_rejects_nonlocal_component_transfer():
    from bench.crop_replay import reconcile

    receptor = {9: row(-1.)}
    reconcile(-1., [row(-.5), row(-.5)], receptor)
    with pytest.raises(ValueError, match="component"):
        reconcile(-1., [row(-.5, -.5)], receptor)
    with pytest.raises(ValueError, match="interaction"):
        reconcile(-1.1, [row(-1.)], receptor)


def test_exclusive_private_artifacts_preserve_failure_and_reject_drift(tmp_path, monkeypatch):
    import subprocess
    from bench.crop_replay import checked, run_once

    path = tmp_path / "attempt"
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("synthetic", 30, output=b"partial", stderr=b"warning")

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        run_once(tmp_path / "unused", b"request", path)
    assert (path / "request").read_bytes() == b"request"
    assert (path / "stdout").read_bytes() == b"partial"
    assert (path / "stderr").read_bytes() == b"warning"
    assert (path / "exit").read_text().strip() == "timeout"
    with pytest.raises(FileExistsError):
        run_once(tmp_path / "unused", b"retry", path)
    with pytest.raises(ValueError, match="digest"):
        checked(path / "request", "0"*64)


def test_only_the_target_z_word_can_change():
    from bench.crop_replay import check_request

    initial = b"DOCK3 mock\nRD3 mock\n388 0 0 0 0\n" + b"1 2 -36.587 6 0 2 0 0\n"*388
    new = str(math.nextafter(-36.587, -math.inf)).encode()
    revised = initial.rsplit(b"-36.587", 1)
    check_request(initial, new.join(revised), -1)
    for bad in (initial, initial.replace(b"-36.587", new, 1),
                initial.replace(b"-36.587", new), new.join(revised)+b"0\n"):
        with pytest.raises(ValueError, match="word"):
            check_request(initial, bad, -1)
