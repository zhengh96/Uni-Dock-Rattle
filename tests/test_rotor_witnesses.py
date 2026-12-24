"""Non-blind five-site record from the development capture at 92fa062f."""

from hashlib import sha256

import pytest

from bench import rotor_witnesses as rw


PACKET = b"""RD3 -8.0 -8.0 -8.0 8.0 8.0 8.0 1
1 0 0 0 0
0.0 0.0 -0.0 6 0.0 2 0 0
1
5 0 3 1 0
0.0 0.0 -0.0 6 0.0 2 0 0
1.0 0.25 -0.0 1 0.0 0 0 0
2.0 0.5 -0.0 1 0.0 0 0 0
3.0 0.0 -0.0 6 0.0 2 0 0
4.0 0.25 -0.0 6 0.0 2 0 0
2 0 1 3 0.0 2 0 4 0
0 1 2 3 0.0 1 0 0
0 1 2 3 0.0 1 0 0
3 0
0 0
0
"""
OUT = b"""ligand 5 3
site 0 2 0 0 9223372036854775808
site 1 0 4607182418800017408 4598175219545276416 9223372036854775808
site 2 0 4611686018427387904 4602678819172646912 9223372036854775808
site 3 2 4613937818241073152 0 9223372036854775808
site 4 2 4616189618054758400 4598175219545276416 9223372036854775808
pair 0 4
pair 3 4
"""
TRACE = b"""rotor 0 2 0 1 3
mobile 0 0
mobile 0 4
state 0 0 -1
state 0 1 -1
state 0 2 0
state 0 3 0
state 0 4 1
rotor 1 0 1 2 3
mobile 1 0
state 1 0 1
state 1 1 -1
state 1 2 -1
state 1 3 0
state 1 4 0
rotor 2 0 1 2 3
mobile 2 0
state 2 0 1
state 2 1 -1
state 2 2 -1
state 2 3 0
state 2 4 0
exclude 3 0
group 0 3 1
group 0 4 0
call 0 01010
call 1 11101
push 0 0 4
group 3 4 0
call 0 11011
push 1 3 4
end 2
"""


def sample():
    return {"request": PACKET, "plain.out": OUT, "observed.out": OUT,
            "plain.err": b"", "observed.err": TRACE, "plain.exit": b"0\n", "observed.exit": b"0\n"}


def test_three_groups_keep_original_ids_and_literal_operands():
    assert sha256(PACKET).hexdigest() == rw.REQUESTS["sparse"]
    text = rw.render("sparse", sample())
    for part in ("R.Run", "C.Pushes", "P.build", "R.prepared", "C.emitted",
                 "of_bits binary64 9223372036854775808", "V.prepare", "sparse_group_2"):
        assert part in text
    assert "(false,true,false,true,false)" in text
    assert "(true,true,true,false,true)" in text


def test_wrong_flags_and_keys_reach_the_checker_without_oracle_repair():
    bad = sample()
    bad["observed.err"] = TRACE.replace(b"01010", b"01110")
    assert "(false,true,true,true,false)" in rw.render("sparse", bad)
    bad = sample()
    bad["observed.err"] = TRACE.replace(b"push 0 0 4", b"push 0 4 0")
    assert "(4,0)" in rw.render("sparse", bad)
    bad = sample()
    bad["observed.out"] = bad["plain.out"] = OUT.replace(b"pair 0 4", b"pair 4 0")
    assert "(4,0)" in rw.render("sparse", bad)


def test_push_before_first_call_preserves_global_ids_but_changes_both_groups():
    bad = sample()
    calls = b"group 0 4 0\ncall 0 01010\ncall 1 11101\n"
    push = b"push 0 0 4\n"
    bad["observed.err"] = TRACE.replace(calls + push, push + calls)
    text = rw.render("sparse", bad)
    assert "R.replay [ (0,3) ] [ sparse_calls_0 ] ≡ [ (0,4) ]" in text
    assert "R.replay [ (0,4) ] [ sparse_calls_1 ] ≡ []" in text
    assert "sparse_appends = [ (0,4), (3,4) ]" in text
    assert "C.Pushes sparse_keys sparse_logs sparse_appends" in text


@pytest.mark.parametrize("field,old,new", [
    ("request", b"2 0 1 3", b"2 1 0 3"), ("plain.exit", b"0", b"2"),
    ("observed.exit", b"0", b"2"), ("plain.err", b"", b"message"),
    ("observed.out", b"pair 0 4", b"pair 4 0"), ("observed.err", b"mobile 0 0", b"mobile 0 2"),
    ("observed.err", b"state 0 0 -1", b"state 0 0 1"), ("observed.err", b"call 1", b"call 2"),
    ("observed.err", b"11011", b"11012"), ("observed.err", b"push 0", b"push 1"),
    ("observed.err", b"end 2", b"end 2\nend 2"), ("observed.err", b"end 2", b"end 3"),
])
def test_reject_unbound_or_malformed_record(field, old, new):
    bad = sample()
    bad[field] = bad[field].replace(old, new)
    with pytest.raises(ValueError):
        rw.render("sparse", bad)


def test_archive_pin_checks_both_arms_before_emission(tmp_path):
    # Use placeholders in the other seven directories to isolate the envelope.
    for case in rw.REQUESTS:
        folder = tmp_path / case
        folder.mkdir()
        for key, value in sample().items():
            (folder / key).write_bytes(value)
    pin, _ = rw.snapshot(tmp_path)
    for key, original in sample().items():
        path = tmp_path / "sparse" / key
        path.write_bytes(original + b"x")
        with pytest.raises(ValueError, match="receipt digest"):
            rw.write_project(tmp_path, pin, tmp_path / "out")
        path.write_bytes(original)
    (tmp_path / "invalid" / "observed.err").unlink()
    with pytest.raises(FileNotFoundError):
        rw.snapshot(tmp_path)
