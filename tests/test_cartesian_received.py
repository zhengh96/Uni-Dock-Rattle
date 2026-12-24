"""Output stream checks are independent of the final computed score."""
from itertools import combinations, product
from pathlib import Path


def emits(candidates, groups, actual):
    if len(candidates) != len(groups):
        return False
    pending = iter(actual)
    for key, calls in zip(candidates, groups):
        if calls and calls[-1] and next(pending, None) != key:
            return False
    return next(pending, None) is None


def test_empty_and_nonempty_emission():
    keys = list(combinations([0, 2, 5], 2))
    # Eligibility and short circuit are checked separately. Here every
    # group is legal, including a skipped pair and a miss on two rotors.
    for groups in product([[], [False, False], [True], [False, True]], repeat=3):
        expected = [k for k, path in zip(keys, groups) if any(path)]
        assert emits(keys, groups, expected)
        assert not emits(keys, groups[1:], expected)
        assert not emits(keys, [*groups, []], expected)
        assert not emits(keys, groups, [*expected, keys[-1]])
        for i, (a, b) in enumerate(expected):
            assert not emits(keys, groups, expected[:i] + expected[i+1:])
            assert not emits(keys, groups, expected[:i] + [(b, a)] + expected[i+1:])
        if len(expected) > 1:
            assert not emits(keys, groups, expected[::-1])


def test_checked_dispatch_from_calls():
    text = (Path(__file__).resolve().parents[1] / "roundoff/src/CartesianReceived.antt").read_text()
    for name in ("emitted", "prepare", "run", "missing", "extra"):
        assert f"pub {name} " in text
    assert "R.prepared " in text and "C.run " in text
    assert "C.Ready " not in text.split("pub run :", 1)[1]
