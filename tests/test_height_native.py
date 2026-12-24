"""Exposed synthetic height cases. These tests do not require the three native images."""
import math

import pytest

from bench import height_native as h
from bench.check_alignment import word


M = math.ulp(0.)


def test_fixed_roster_and_smallest_words():
    roster = h.roster()
    assert len(roster) == len(set(roster)) == 45
    assert sum(h.reference(c).active for c in roster) == 31
    for k, heights in ((3, (1, 0, 0)), (5, (2, 1, 1))):
        for shift, height in zip((-1, 0, 1), heights, strict=True):
            positive = h.reference(h.Case(-1074, shift, k))
            negative = h.reference(h.Case(-1074, shift, k, -1))
            assert positive.height == height * M and positive.weighted > 0
            assert negative.weighted == positive.weighted and negative.dz == -positive.dz < 0
    assert h.reference(h.Case(-537, -1, 2)).height == 0
    assert h.reference(h.Case(-537, -1, 2)).weighted > 0
    assert not h.reference(h.Case(-537, 0, 2)).active


def test_exact_input_words_and_no_unexpected_pairs():
    packets = [h.packet(c) for c in h.roster()]
    assert len({data for _, data in packets}) == 45
    for c, (case, data) in zip(h.roster(), packets, strict=True):
        assert case.grid and case.lookup == (True,) * 4
        contacts = h.exact_contacts(case.pocket, case.receptor, case.ligand)
        assert contacts.heavy == (0,) and contacts.inter == contacts.intra == contacts.pairs == ()
        h.check_words(c, data)
    for index in (6, 7, 8, 12):
        lines = packets[0][1].splitlines(keepends=True)
        lines[index] = lines[index].replace(b"-5e-324", b"0.0").replace(b"1.5e-323", b"0.0").replace(
            b"5e-324", b"0.0")
        with pytest.raises(ValueError):
            h.check_words(h.roster()[0], b"".join(lines))


def test_single_round_mismatch_survives_staged_agreement():
    c = h.Case(-1074, 0, 3, 1, 1)
    ref = h.reference(c)
    assert word(ref.subtotal) == 8_010_531
    assert word(ref.weighted) == 4_005_265
    assert word(ref.subtotal / 2) == 4_005_266
    row = h.compare(c, ref.subtotal / 2, ref.dz)
    assert row["energy"]["delta"] == 1 and row["energy"]["class"] == "different"
    assert row["half_subtotal"] == row["energy"]["actual"]
    assert h.compare(c, 0., ref.dz)["energy"]["class"] == "lost"
    assert not h.compare(c, ref.weighted, -ref.dz)["dz_close"]
    assert h.compare(c, ref.weighted, -ref.dz)["dz"]["class"] == "sign"
    assert h.compare(c, ref.weighted, 0.)["dz"]["class"] == "lost"
    with pytest.raises(ValueError):
        h.compare(c, math.inf, ref.dz)


def test_controls_distinguish_subnormal_magnitude_and_side():
    assert set(h.CONTROLS) == {-5, -3, -1, 1, 3, 5}
    for n in h.CONTROLS:
        case, raw = h.control(n)
        assert not case.grid and str(n*M).encode() in raw
        dy = math.copysign(10., n)
        assert h.wall_ok(n, (abs(n)*10*M, 0., dy, 0.))
        assert not h.wall_ok(n, (0., 0., dy, 0.))
        assert not h.wall_ok(n, (abs(n)*10*M, 0., -dy, 0.))


def test_no_other_binary_or_verdict_can_replace_a_pinned_build(tmp_path):
    executable = tmp_path / "observed/enum_probe"
    verdict = tmp_path / "project/bazel-out/k8-fastbuild/bin/enum_probe/enum_probe.verdict"
    executable.parent.mkdir()
    verdict.parent.mkdir(parents=True)
    binary = b"\x7fELFsynthetic"
    executable.write_bytes(binary)
    verdict.write_bytes(binary)
    (tmp_path / "exit").write_text("0\n")
    (tmp_path / "revision").write_text(h.BUILDS[0][0] + "\n")
    with pytest.raises(ValueError):
        h.image(tmp_path, *h.BUILDS[0])
    assert h.image(tmp_path, h.BUILDS[0][0], h.sha(binary)) == binary
    verdict.write_bytes(binary + b"changed")
    with pytest.raises(ValueError):
        h.image(tmp_path, h.BUILDS[0][0], h.sha(binary))


def test_no_rounding_or_transport_failure_is_hidden_by_other_matches():
    rows = []
    for c in h.roster():
        ref = h.reference(c)
        rows.append(dict(status="ok", **h.compare(c, ref.weighted, ref.dz)))
    walls = [dict(status="ok", correct=True) for _ in h.CONTROLS]
    assert h.summarize(rows, walls)["exit"] == 0
    with pytest.raises(ValueError):
        h.summarize(rows[:-1], walls)
    rows[0]["energy"] = h.compare(h.roster()[0], 0., 0.)["energy"]
    assert h.summarize(rows, walls)["exit"] == 1
    walls[0]["correct"] = False
    assert h.summarize(rows, walls)["exit"] == 2
    walls[0]["correct"] = True
    rows[1] = dict(status="timeout")
    summary = h.summarize(rows, walls)
    assert summary["exit"] == 2 and summary["energy"]["lost"] == summary["energy"]["timeout"] == 1


def test_frozen_request_identity_and_wrong_development_report(tmp_path):
    assert h.sha(h.manifest(h.requests())) == "7bb2f0a4ce4ef4c118adc3107103c4700ff679681b8cb1662f1598f49085a739"
    path = tmp_path / "ddef691-final.json"
    path.write_text('{"rows":[]}')
    with pytest.raises(ValueError):
        h.development(path, "ddef691")
