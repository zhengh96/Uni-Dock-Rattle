"""Distinguish one finite continuation from separately feasible endpoints."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def replay(initial, writes):
    values = initial.copy()
    for i, dx in writes:
        values[i] += dx
    return [x.hex() for x in values]


def test_finite_roster_is_shared_not_chosen_after_replay():
    # Different rosters, identical total-field outcome on the zero store.
    sites = [1]
    padded = [1, 0]
    writes = [(1, 0.0)]
    assert replay([1.0, 0.0], writes) == replay([1.0, 0.0], [])
    assert all(i < len(padded) for i, _ in writes)
    assert not all(i < len(sites) for i, _ in writes)


def test_empty_history_is_stronger_than_unchanged_word():
    initial = [1.0, 0.0]
    writes = [(0, 1.0), (0, -1.0)]
    assert replay(initial, writes) == replay(initial, [])
    assert [dx for i, dx in writes if i == 0] == [1.0, -1.0]
    assert [dx for i, dx in writes if i == 1] == []


def test_extension_independence_and_the_last_slot():
    roster = [-0.0, 1.0]
    writes = [(1, 1.0), (0, 0.0), (1, 1.0)]
    left = replay(roster + [42.0], writes)
    right = replay(roster + [-1.0], writes)
    assert left[:2] == right[:2] == [(0.0).hex(), (3.0).hex()]
    assert left[2] != right[2]
    assert replay([-0.0, 0.0], writes)[1] != left[1]


def test_joint_module():
    source = (ROOT / "roundoff/src/CartesianSafeEnd.antt").read_text()
    for name in ("silent", "extend", "joint", "plain", "centered", "witness"):
        assert f"pub {name} :" in source


def test_entry_points_bind_the_contact_roster_before_taking_the_suffix():
    root = ROOT / "roundoff/src"
    old = (root / "CartesianProgram.antt").read_text()
    safe = (root / "CartesianSafeEnd.antt").read_text()

    def signature(text, name):
        header = text.split(f"pub {name} :", 1)[1].split(f"\n{name} ", 1)[0]
        return " ".join(header.split())

    for name in ("plain", "centered"):
        original = signature(old, name)
        assert original.count(" Result ") == 1
        assert signature(safe, name) == original.replace(" Result ", " Safe sites ")


def test_unequal_observed_and_replay_destinations_even_with_equal_words():
    actual = [(0, 0.0)]
    other = [(1, 0.0)]
    assert replay([1.0, 1.0], actual) == replay([1.0, 1.0], other)
    assert [i for i, _ in actual] != [i for i, _ in other]
