"""Separate terminal-word changes from silent omissions in the host tail."""
import struct

import pytest

from bench import tail_host as tail


def word(value):
    return str(int.from_bytes(struct.pack(">d", value), "big"))


def test_expected_terminals_and_zero_addition():
    expected = tail.expected()
    assert expected["off"] == ["bias off 0", f"add {word(10)} 0 {word(10)}", f"end {word(10)}"]
    assert expected["small_first"][-1] == f"end {word(1)}"
    assert expected["large_first"][-1] == f"end {word(1 - 2**-50)}"
    assert expected["rounded"][-1] == "end 0"
    assert any(line.endswith(" " + word(-0.)) for line in expected["small_first"]
               if line.startswith("ring "))


def test_reject_unchanged_terminal_with_bad_history():
    for change in ("omit", "duplicate", "signed"):
        rows = tail.expected()
        if change == "omit":
            del rows["off"][1]
        elif change == "duplicate":
            rows["off"].insert(1, rows["off"][1])
        else:
            rows["off"][0] = f"bias off {word(-0.)}"
        with pytest.raises(ValueError, match="off"):
            tail.verify(rows)


def test_nonzero_weight_with_signed_zero_product():
    rows = tail.expected()["subnormal"]
    assert rows[-2].split() == ["finish", word(11), word(-(2**-1074)), word(0.5),
                                word(-0.), word(11)]
    assert rows[-1] == f"end {word(11)}"


@pytest.mark.parametrize("bad", [
    b"garbage\ncase off\ntail\nend 0\n",
    b"case off\nring 1 1 1\ntail\nend 0\n",
    b"case off\nadd invalid\ntail\nend 0\n",
    b"case off\nend 0\ncase off\nend 0\n",
])
def test_fail_closed_on_corrupt_prefix(bad):
    with pytest.raises(ValueError):
        tail.decode(bad)


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("tail")
    return tail.capture(folder / "results")


def test_search_export_agrees_with_reference_and_plain_build(runs):
    tail.verify(runs["trace"])
    assert {k: [v[-1]] for k, v in runs["trace"].items()} == runs["plain"]
    tail.check(runs)
    assert runs["skip_bias"]["off"] == runs["plain"]["off"]
    assert runs["skip_add"]["off"] == ["bias off 0", *runs["plain"]["off"]]


@pytest.mark.parametrize("variant,case,new_energy", [
    ("skip_bias", "off", None),
    ("skip_add", "off", None),
    ("empty_strain", "empty", None),
    ("positive_only", "subnormal", None),
    ("reverse", "small_first", 1 - 2**-50),
    ("fuse", "rounded", -2**-54),
])
def test_compiled_faults(runs, variant, case, new_energy):
    with pytest.raises(ValueError, match=case):
        tail.verify(runs[variant])
    if new_energy is None:
        assert all(v[-1] == runs["trace"][k][-1] for k, v in runs[variant].items())
    else:
        assert runs[variant][case][-1] == f"end {word(new_energy)}"
