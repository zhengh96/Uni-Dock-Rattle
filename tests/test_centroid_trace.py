"""Constructed centroid frame, including a mean exactly on the upper wall."""
import hashlib
import json
import math

import pytest

from bench.check_alignment import word
from bench.centroid_trace import validate


def sample():
    i = 1 / 3
    frame = [
        ("50acc", [3] + [word(x) for x in (1., 3., 5., -12., 21., -1., -2., -3.,
                                             5. * i, 2., 4., -7.5)]),
        ("50ad4", [word(i), word(5. * i)]),
        ("50b0e", [word(-4.)]),
        ("50b54", [word(7.)]),
        ("50b9d", [word(-7.5), word(50.), word(0.), word(-10.), word(10.)]),
        ("50be6", [word(42.5), word(0.), word(i * -10.), word(i * 10.)]),
    ]
    return frame


def encode(rows):
    return "".join("reach " + addr + "".join(f" {w:016x}" for w in words) + "\n"
                   for addr, words in rows)


def test_all_observed_outputs_are_checked():
    assert validate(encode(sample())) == {"count": 3, "nonzero_shares": 2}
    for i in range(1, 6):
        for j in range(len(sample()[i][1])):
            rows = sample()
            rows[i][1][j] ^= 1
            with pytest.raises(ValueError):
                validate(encode(rows))


def test_closed_face_is_sensitive_to_reciprocal_rounding():
    rows = sample()
    rows[1][1][1] = word(5. / 3.)
    with pytest.raises(ValueError):
        validate(encode(rows))


@pytest.mark.parametrize("index,value", [(0, 0), (0, 4), (1, word(-1.)), (2, word(3.5)),
                                         (3, word(float("inf"))), (6, word(3.))])
def test_unusable_frame_inputs(index, value):
    rows = sample()
    rows[0][1][index] = value
    with pytest.raises(ValueError):
        validate(encode(rows))


def test_no_skipping_or_reordering():
    rows = sample()
    for bad in (rows[:-1], rows + rows[:1], rows[::-1]):
        with pytest.raises(ValueError):
            validate(encode(bad))


def sites():
    xyz = [(1., -4., 7.), (9., -4., 7.), (1., -4., 7.), (3., -4., 7.)]
    delta = 10. * (1. / 3.)
    before, after = [], []
    for i, p in enumerate(xyz):
        kind = 0 if i == 1 else 2
        g = [-0., float(i), -3.]
        before.append([kind, *map(word, p), *map(word, g)])
        new = [0., g[1] - delta, g[2] + delta] if kind else g
        after.append(list(map(word, new)))
    return {"sizes": [4, 4, 4], "before": before, "after": after}


def test_site_transfer_differentiates_rounded_and_exact_face():
    from bench.centroid_sites import audit
    result = audit(encode(sample()), sites())
    assert result["stable_axes"] == 2
    assert result["different_slopes"] == 1
    assert result["rows"] == 4 and result["active"] == 3
    assert result["support_gap"] > 0


@pytest.mark.parametrize("which,index,field", [
    ("before", 0, 0), ("before", 0, 2), ("before", 3, 5),
    ("after", 1, 0), ("after", 2, 1), ("after", 3, 2),
])
def test_site_corruption(which, index, field):
    from bench.centroid_sites import audit
    data = sites()
    data[which][index][field] ^= 2**52 if field else 2
    with pytest.raises(ValueError):
        audit(encode(sample()), data)


def test_site_truncation_and_nonfinite_word():
    from bench.centroid_sites import audit
    for key in ("before", "after", "sizes"):
        data = sites()
        data[key].pop()
        with pytest.raises(ValueError):
            audit(encode(sample()), data)
    data = sites()
    data["before"][1][1] = word(float("nan"))
    with pytest.raises(ValueError):
        audit(encode(sample()), data)


def test_replay_binds_sites_even_when_rounded_results_collide(tmp_path, monkeypatch):
    from bench import centroid_sites as probe, centroid_trace

    data = sites()
    words = encode(sample())
    (tmp_path / "words").write_text(words)
    (tmp_path / "previous").write_text(words)
    (tmp_path / "sites.json").write_text(json.dumps(data))
    (tmp_path / "gdb.exit").write_bytes(b"0\n")
    (tmp_path / "gdb.log").write_text(words)
    (tmp_path / "request").write_bytes(b"request")
    (tmp_path / "response").write_bytes(b"response")
    binary = tmp_path / "binary"
    binary.write_bytes(b"fixture")
    monkeypatch.setattr(centroid_trace, "ELF", hashlib.sha256(b"fixture").hexdigest())
    args = binary, tmp_path, tmp_path / "response", tmp_path / "previous"
    sealed = probe.fingerprint(tmp_path)
    assert probe.replay(*args, sealed)["different_slopes"] == 1
    data["before"][-1][1] = word(math.nextafter(3., 0.))
    assert probe.audit(words, data)["different_slopes"] == 0
    (tmp_path / "sites.json").write_text(json.dumps(data))
    with pytest.raises(ValueError, match="fingerprint"):
        probe.replay(*args, sealed)
    (tmp_path / "gdb.exit").write_bytes(b"1\n")
    with pytest.raises(ValueError, match="exit"):
        probe.replay(*args, probe.fingerprint(tmp_path))
