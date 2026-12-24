"""Closed synthetic replies test the checker, not the implementation."""
from fractions import Fraction
import hashlib
import math
import subprocess

import pytest

from bench import carry_native_check as audit
from bench.check_alignment import word
from bench.check_bins import coefficients, scale

T = math.ulp(0.0)
A = (8., 0., 0., T, 2.**-536, 2.**-536)
B = (8., 0., 0., T, 2.**-535, T)
C = (3., 1.5, 1., T, 0., 0.)
D = (3., 1.5, 1., 0., 0., 0.)


def synthetic(row):
    left, right = row[:3], row[3:]
    q = sum((Fraction(x)-Fraction(y))**2 for x, y in zip(left, right, strict=True))
    sq = [(x-y)**2 for x, y in zip(left, right, strict=True)]
    s = sq[0] + sq[1] + sq[2]
    r = math.sqrt(s)
    bins = coefficients(list(map(scale, left)), list(map(scale, right)))
    return [f"{word(s)} {word(r)}",
            f"{int(s < 64-2.**-40)} {int(s > 64+2.**-40)}",
            " ".join(map(str, [int(q < 64), *bins])),
            f"{word(r)} {word(r-4)}" if q < 64 else "outside",
            str(-11 if q < Fraction(49, 4) else 1 if q < 64 else 0)]


def replies(rows):
    return b"".join((line+"\n").encode() for row in rows for line in synthetic(row))


def test_positive_and_negative_residues_disappear_on_rounding():
    rows = tuple(audit.cases())
    assert {A, B, C, D}.issubset(rows)
    assert synthetic(A)[0] == synthetic(B)[0]
    assert synthetic(C)[0] == synthetic(D)[0]
    assert [synthetic(row)[-1] for row in (A, B, C, D)] == ["1", "0", "-11", "1"]
    counts = audit.verify(rows, replies(rows))
    for key in ("outer", "inner"):
        assert min(counts[key][x] for x in ("less", "equal", "greater", "rounded_wrong")) > 0
    assert counts["rows"] == len(rows)
    commands = audit.requests(rows).splitlines()
    assert len(commands) == len(rows)*5
    for i, row in enumerate(rows):
        norm, band, bins, surface, shell = commands[i*5:i*5+5]
        words = b" ".join(str(word(x)).encode() for x in row)
        assert [norm, bins, shell] == [op+b" "+words for op in (b"norm", b"bins", b"shell")]
        assert band == b"band "+synthetic(row)[0].split()[0].encode()
        assert surface == b"surface "+words+f" {word(2.)} {word(2.)}".encode()


@pytest.mark.parametrize("row,index,wrong", [
    (A, 0, f"{word(64.)-1} {word(8.)}"),
    (A, 1, "0 1"),
    (A, 3, "outside"),
    (A, 3, f"{word(8.)} {word(4.)-1}"),
    (B, 3, f"{word(8.)} {word(4.)}"),
    (C, 4, "1"),
    (D, 4, "-11"),
    (C, 4, "-011"),
])
def test_wrong_visible_response(row, index, wrong):
    lines = synthetic(row)
    lines[index] = wrong
    with pytest.raises(ValueError):
        audit.verify([row], ("\n".join(lines)+"\n").encode())


@pytest.mark.parametrize("fault", ["sign", "rebalance", "truncate", "duplicate", "swap"])
def test_sign_and_stream_controls(fault):
    lines = synthetic(A)
    if fault == "sign":
        lines[2] = "0"+lines[2][1:]
    elif fault == "rebalance":
        # Wrong raw bins, same sign and same exact polynomial.
        bins = list(map(int, lines[2].split()))
        bins[1] += 1 << 26
        bins[2] -= 1
        lines[2] = " ".join(map(str, bins))
    elif fault == "truncate":
        lines.pop()
    elif fault == "duplicate":
        lines.append(lines[-1])
    else:
        lines[0], lines[1] = lines[1], lines[0]
    with pytest.raises(ValueError):
        audit.verify([A], ("\n".join(lines)+"\n").encode())


def test_one_invocation_pinned_replay_and_failure_preservation(tmp_path, monkeypatch):
    binary = tmp_path/"numeric_probe"
    binary.write_bytes(b"synthetic executable")
    pin = hashlib.sha256(binary.read_bytes()).hexdigest()
    rows = tuple(audit.cases())
    good = replies(rows)
    attempts = []

    def fake(args, *, input, **kwargs):
        assert input == audit.requests(rows)
        attempts.append(args)
        if len(attempts) == 1:
            return subprocess.CompletedProcess(args, 0, good, b"")
        if len(attempts) == 2:
            return subprocess.CompletedProcess(args, 2, good, b"partial")
        raise subprocess.TimeoutExpired(args, 5, output=b"prefix")

    monkeypatch.setattr(subprocess, "run", fake)
    out = tmp_path/"positive"
    with pytest.raises(ValueError, match="binary"):
        audit.run(binary, tmp_path/"untrusted", "0"*64)
    seal = audit.run(binary, out, pin)
    assert (out/"stdout").read_bytes() == good
    assert (out/"request").read_bytes() == audit.requests(rows)
    assert seal == hashlib.sha256((out/"receipt.json").read_bytes()).hexdigest()
    assert audit.replay(out, pin, seal) == audit.verify(rows, good)
    for target in ("request", "stdout", "stderr", "receipt.json"):
        path = out/target
        saved = path.read_bytes()
        path.write_bytes(saved+b" ")
        with pytest.raises(ValueError):
            audit.replay(out, pin, seal)
        path.write_bytes(saved)
    with pytest.raises(ValueError):
        audit.replay(out, "0"*64, seal)
    with pytest.raises(FileExistsError):
        audit.run(binary, out, pin)
    assert len(attempts) == 1
    for name, raw in (("bad", good), ("timeout", b"prefix")):
        with pytest.raises(ValueError):
            audit.run(binary, tmp_path/name, pin)
        assert (tmp_path/name/"stdout").read_bytes() == raw
        assert (tmp_path/name/"receipt.json").is_file()
    assert len(attempts) == 3


@pytest.mark.parametrize("fault", ["changed-word", "rounded-inner", "rounded-outer", "failed"])
def test_resealed_records_still_need_the_fixed_inputs_and_exact_decisions(tmp_path, fault):
    rows = tuple(audit.cases())
    payload, stdout = audit.requests(rows), replies(rows)
    status = 0
    if fault == "changed-word":
        # +0 and -0 give identical numerical answers but are different requests.
        payload = payload.replace(b" 9223372036854775808\n", b" 0\n", 1)
    elif fault == "failed":
        status = 2
    else:
        lines = stdout.splitlines(keepends=True)
        if fault == "rounded-inner":
            lines[5*rows.index(C)+4] = b"1\n"
        else:
            # Make the two host responses agree on the same incorrect exclusion.
            i = 5*rows.index(A)
            lines[i+3:i+5] = [b"outside\n", b"0\n"]
        stdout = b"".join(lines)
    pin = "a"*64
    record = audit.receipt(pin, payload, stdout, b"", status)
    for name, data in (("request", payload), ("stdout", stdout), ("stderr", b""), ("receipt.json", record)):
        (tmp_path/name).write_bytes(data)
    with pytest.raises(ValueError):
        audit.replay(tmp_path, pin, hashlib.sha256(record).hexdigest())
