"""Analytic controls independent of the local-angle implementation."""

from fractions import Fraction as Q
import hashlib
import json
import math
import sys

import pytest


def horizontal(z, h=1., a=1.):
    return ((0., a, 0.), (0., 0., 0.), (1., 0., 0.), (1., -h, z))


@pytest.mark.parametrize("sign", [-1, 1])
def test_exact_branches_after_rounding_collision(sign):
    from bench.tolerance_oracle import enclose

    z = 2.**-26
    drop = enclose(horizontal(sign*z), math.nextafter(z, 0.))
    assert drop.status == "active" and drop.side == sign
    tol = 1.625*z
    rise = enclose(horizontal(sign*math.nextafter(tol, math.inf), a=1.25), tol)
    assert rise.status == "flat" and rise.side == sign
    assert rise.bounds[1] < Q(tol)
    assert enclose(horizontal(0.), tol).status == "flat"


def test_irrational_axis_length_and_coarse_precision():
    from bench.tolerance_oracle import enclose

    # BC=(1,1,0), P=(1,-1,0), R=(-1,1,z) gives tan(delta)=z/sqrt(2).
    z = 2.**-24
    p = ((1,-1,0), (0,0,0), (1,1,0), (0,2,z))
    tau = math.atan(z/math.sqrt(2))
    assert enclose(p, tau, bits=8).status == "unresolved"
    result = enclose(p, tau)
    lo, hi = result.bounds
    assert result.status in {"active", "flat"} and result.side == -1
    t2 = Q(z)**2/2
    assert t2*(1-t2/3)**2 < lo*lo <= hi*hi < t2*(1-t2/3+t2**2/5)**2
    assert (hi-lo) < Q(1, 2**155)
    assert enclose(tuple(reversed(p)), tau) == result


def test_exact_subnormal_and_wide_exponent_ranges():
    from bench.tolerance_oracle import enclose

    tiny = math.ulp(0.)
    assert enclose(horizontal(tiny), tiny).status == "flat"
    assert enclose(horizontal(tiny, .75), tiny).status == "active"
    huge = sys.float_info.max
    points = ((-huge,1,0), (-huge,0,0), (huge,0,0), (huge,-1,2.**-26))
    assert enclose(points, 2.**-27).status == "active"


def test_domain_and_input_rejections():
    from bench.tolerance_oracle import enclose

    for points in (horizontal(1.), horizontal(0., -1.), horizontal(0., 0.), ((0,0,0),)*4):
        result = enclose(points, .01)
        assert result.status == "unresolved" and result.reason and result.bounds is None
    for tol in (0., -1., math.inf, math.nan, True):
        with pytest.raises(ValueError):
            enclose(horizontal(.01), tol)
    for points in (horizontal(math.nan), horizontal(1.)[:3], [(0,0)]*4):
        with pytest.raises(ValueError):
            enclose(points, .01)


def test_non_unit_axis_covariance_and_translation():
    from bench.tolerance_oracle import expected

    p = ((1.25,-.75,.25), (0.,0.,0.), (1.,1.,1.), (-.5,1.5,.5+2.**-26))
    base = expected(p, 2.**-29, 0, 1.)
    assert base["status"] == "active"
    e, *g = base["reference"]
    assert e > 0 and all(abs(g[j]) > 0 for j in (3, 6))
    assert all(abs(math.fsum(g[i::3])) < 1e-15 for i in range(3))
    moved = tuple((y+4, z-2, x+1) for x, y, z in p)
    check = expected(moved, 2.**-29, 0, 1.)["reference"]
    assert tuple(check) == (e, *(g[i+j] for i in range(0, 12, 3) for j in (1,2,0)))
    # Here T < 0 and increasing D.z increases both delta and the energy.
    assert base["side"] == -1
    dz = .5*math.sqrt(3) / ((3+2.**-52)*(math.pi/2-2.**-29))
    assert math.isclose(g[-1], dz, rel_tol=2e-15)
    reflected = tuple((x, y, -z) for x, y, z in p)
    other = expected(reflected, 2.**-29, 0, 1.)
    assert other["side"] == 1 and other["reference"][-1] == -g[-1]


def test_skip_and_unresolved_are_distinct():
    from bench.tolerance_oracle import expected

    short = expected(horizontal(2.**-27, a=2.**-30), 2.**-28, 0, 1.)
    assert short["status"] == "active" and short["frame"] == "skip"
    assert short["reference"] == [0.]*13
    outside = expected(horizontal(1.), .01, 0, 1.)
    assert outside["status"] == "unresolved" and outside["reference"] is None
    overflow = expected(horizontal(2.**-30, .125), 2.**-30, 0, sys.float_info.max)
    assert overflow["status"] == "active" and overflow["reference"] is None
    assert "unresolved" in overflow["reason"]


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("kind", [0, 1])
def test_oblique_threshold_against_projected_closed_form(sign, kind):
    from bench.tolerance_oracle import expected

    z = sign*2.**-26
    p = ((1.25,-.75,.25), (0.,0.,0.), (1.,1.,1.), (-.5,1.5,.5+z))
    tau = float.fromhex("0x1.279a74590331cp-27")
    # tan(delta)=|z|/sqrt(3). Compare squared one- and two-correction bounds.
    t2 = Q(z)**2/3
    higher = math.nextafter(tau, math.inf)
    assert Q(tau)**2 < t2*(1-t2/3)**2
    assert t2*(1-t2/3+t2**2/5)**2 < Q(higher)**2
    assert expected(p, higher, kind, 1.)["status"] == "flat"
    field = expected(p, tau, kind, 1.)["reference"]
    # The two end directions are (A-B) cross BC and BC cross (D-C).
    # Translate the axis while preserving each projection for the middle rows.
    scale = sign*.5*math.sqrt(3)/(math.pi/(kind+2)-tau)
    for j, (a, d) in enumerate(zip((-1.,-1.,2.), (-1+z,-1-z,2.), strict=True)):
        first = scale*a/6
        last = scale*d/(6+2*z*z)
        correction = -.25*first - (-.5+z/3)*last
        control = [first, -first-correction, correction-last, last]
        for actual, wanted in zip(field[1+j::3], control, strict=True):
            assert math.isclose(actual, wanted, rel_tol=2.e-14, abs_tol=1.e-16)


def test_export_preserves_identity_and_original_failures(tmp_path):
    from bench.tolerance_oracle import export
    from bench.offset_review import cases, oracle
    from bench.offset_native import requests

    dest = tmp_path/"cases"
    digest = export(dest)
    assert digest == "86484a20851dc16a5389a9583f4f7d864a63a2952fed8ec8f72cd48e4bf486e9"
    rows = json.loads((dest/"expected.json").read_text())["rows"]
    assert len(rows) == 31
    for name, row in rows.items():
        raw = (dest/name/"request").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["request_sha256"]
    for case, packet in requests()[0]:
        old = cases()[case.name]
        if old.tau <= 0 or not case.grid and old.h < 16:
            continue
        assert (dest/case.name/"request").read_bytes() == packet
        e, *grad = oracle(old)
        assert rows[case.name]["reference"] == [.5*e, *grad]
    assert rows["false-overflow"]["reference"] == [0.]*13
    assert {row["status"] for key, row in rows.items() if key.startswith("oblique-")} == {"active", "flat"}
    with pytest.raises(FileExistsError):
        export(dest)
