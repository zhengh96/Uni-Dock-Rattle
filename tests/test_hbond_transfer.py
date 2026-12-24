"""RR-02-UDR-GAP. Recheck a targeted historical probe capture."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path

import pytest


@pytest.fixture
def capture():
    raw = (Path(__file__).parent / "fixtures/hbond-gap-probes.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "03570d72c434db19f9cafc87be6600f4cb75ae3cc04685e9bdde8a076d732866"
    return json.loads(raw)


def test_opposite_gap_signs_collide_at_the_native_endpoint(capture):
    from bench.hbond_transfer import replay

    cases = replay(capture)
    left, endpoint, right = (cases[k] for k in ("left", "endpoint", "right"))
    assert [Q(row["exact_gap"]) * 2**54 for row in (left, endpoint, right)] == [-3, 0, 1]
    assert len({capture["responses"][k]["rd3"] for k in ("left", "endpoint", "right")}) == 1
    for row in (left, endpoint, right):
        assert row["gap"] == row["bond_dr"] == 0
        assert row["margin"] == "unresolved"
        assert -0.054 < row["energy"] < -0.053
        assert -0.00054 < row["gx"] < -0.00053
        assert abs(row["energy_error"]) < 5e-16
    assert Q(left["ideal_bond_dr"]) == Q(-.767) / Q(-.7)
    assert Q(right["ideal_bond_dr"]) == Q(endpoint["ideal_bond_dr"]) == 0
    assert -1.096 < left["gx_error"] < -1.095
    assert abs(right["gx_error"]) < 5e-16
    for k in ("saturated", "ramp", "off"):
        assert cases[k]["margin"] == k
        assert abs(cases[k]["gx_error"]) < 5e-14
    assert 1.095 < cases["ramp"]["bond_dr"] < 1.096


def test_margin_includes_flat_ties_but_never_certifies_a_ramp_touching_a_knot():
    from bench.hbond_transfer import branch

    lo, e = Q(-.7), Q(1, 2**37)
    assert branch(lo-e) == "saturated"
    assert branch(lo+e) == branch(-e) == "unresolved"
    assert branch(lo+2*e) == branch(-2*e) == "ramp"
    assert branch(e) == "off"
    assert branch(lo, 0) == "saturated" and branch(0, 0) == "off"
    with pytest.raises(ValueError):
        branch(0, -e)


def test_transfer_budget_distinguishes_energy_from_radial_derivative(capture):
    from bench.hbond_transfer import replay

    cases = replay(capture)
    for row in cases.values():
        assert abs(Q(row["bond"]) - Q(row["ideal_bond"])) <= Q(row["bond_bound"])
        if row["margin"] == "unresolved":
            assert row["bond_dr_bound"] is None
        else:
            error = abs(Q(row["bond_dr"]) - Q(row["ideal_bond_dr"]))
            assert error <= Q(row["bond_dr_bound"]) == Q(1, 2**41)
    assert abs(Q(cases["left"]["ideal_bond_dr"])) > 1


def test_exact_geometry_gradient_by_resolved_energy_differences(capture):
    from bench.hbond_transfer import replay

    def energy(t):
        value = max(D(0), min(D(1), t / D(-.7)))
        result = (D(-.0534)*(-4*t*t).exp() + D(-.0034)*(-((t-3)/2)**2).exp()
                  + D(.840245)*min(t, D(0))**2 + D(-.767)*value)
        assert result < 0  # the positive-energy cap is inactive for these fixtures
        return result

    cases = replay(capture)
    with localcontext() as ctx:
        ctx.prec = 148
        step = D("1e-44")
        for name, row in cases.items():
            packet = capture["requests"][name]["rd3"].splitlines()
            ligand, receptor = (D(float(packet[i].split()[0])) for i in (5, 2))
            gap = ligand - receptor - D("3.5")
            assert Q(gap) == Q(row["exact_gap"])
            assert float(energy(gap)) == row["ideal_energy"]
            if gap == 0:
                # The endpoint convention selects the right derivative.
                slope = (energy(step) - energy(gap)) / step
                assert (energy(gap) - energy(-step)) / step - slope > 1
            else:
                assert min(abs(gap), abs(gap - D(-.7))) > step
                slope = (energy(gap + step) - energy(gap - step)) / (2 * step)
            assert float(slope) == row["ideal_gx"]


def test_archive_identity_is_checked_before_offline_use(capture, tmp_path):
    from bench.hbond_transfer import archive

    capture["binary"]["enum_probe"] = capture["binary"]["numeric_probe"]
    alternate = tmp_path / "declared.json"
    alternate.write_text(json.dumps(capture, indent=2, sort_keys=True) + "\n")
    with pytest.raises(ValueError, match="archive"):
        archive(alternate)


@pytest.mark.parametrize("section,op", [
    ("requests", "rd3"), ("requests", "surface"), ("responses", "surface"),
    ("responses", "rd3"), ("responses", "hbond"), ("responses", "search_gradient"),
])
def test_cross_case_replacement_fails(capture, section, op):
    from bench.hbond_transfer import replay

    # The endpoint cases have identical responses but different coordinates.
    other = "right" if section == "requests" else "ramp"
    capture[section]["left"][op] = capture[section][other][op]
    with pytest.raises(ValueError):
        replay(capture)


def test_unreviewed_probe_and_matching_verdict_fail_before_execution(tmp_path, monkeypatch):
    from bench import hbond_transfer as probes

    for name in ("enum_probe", "numeric_probe"):
        for suffix in ("", ".verdict"):
            (tmp_path / (name + suffix)).write_bytes(b"unreviewed")

    def unexpected(*args, **kwargs):
        pytest.fail("unreviewed probe reached the execution step")

    monkeypatch.setattr(probes.subprocess, "run", unexpected)
    with pytest.raises(ValueError, match="archived binary"):
        probes.collect(tmp_path)


def test_native_replay_rejects_raw_drift_even_when_parsed_values_agree(capture, monkeypatch, tmp_path):
    from bench import hbond_transfer as probes

    capture["responses"]["left"]["rd3"] = capture["responses"]["left"]["rd3"].removesuffix("\n")
    assert probes.replay(capture) == probes.replay(probes.archive())
    monkeypatch.setattr(probes, "collect", lambda folder: capture)
    with pytest.raises(ValueError, match="native replay"):
        probes.main(["--native", str(tmp_path)])


def test_native_collection_retains_line_endings(tmp_path, monkeypatch, capture):
    from bench import hbond_transfer as probes

    # Match the fixture digests to two temporary programs, both emitting CRLF.
    for name in ("enum_probe", "numeric_probe"):
        path = tmp_path / name
        path.write_bytes(b"#!/bin/sh\nprintf '1\\r\\n'\n")
        path.chmod(0o700)
        path.with_suffix(".verdict").write_bytes(path.read_bytes())
        capture["binary"][name] = probes.digest(path)
    monkeypatch.setattr(probes, "archive", lambda: capture)
    data = probes.collect(tmp_path)
    assert data["responses"]["left"]["rd3"] == "1\r\n"
