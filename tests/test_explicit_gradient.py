"""Diagnostic controls for the explicit D-H-A weight and its three gradient rows."""
from itertools import combinations

import pytest

from bench import check_explicit_gradient as probe
from bench.check_alignment import word


def test_length_and_angle_endpoints():
    rows = dict(probe.cases())
    assert len(rows) == len(list(probe.cases())) == 20
    for prefix, expected in (("donor", ("short", "ramp", "ramp")),
                             ("acceptor", ("short", "ramp", "ramp")),
                             ("lower", ("full", "full", "ramp")),
                             ("upper", ("ramp", "zero", "zero"))):
        assert tuple(probe.staged(rows[f"{prefix}-{step}"])[0]
                     for step in ("below", "at", "above")) == expected
    for name in ("negative-zero", "upper-at", "coincident"):
        assert tuple(map(word, probe.staged(rows[name])[1])) == (0,) * 10
    # A nonconstant planar response has negative zero on both outer z axes.
    values = probe.staged(rows["donor-at"])[1]
    assert tuple(word(values[i]) for i in (3, 6, 9)) == (1 << 63, 0, 1 << 63)


def test_rounding_changes_the_real_branch():
    rows = dict(probe.cases())
    for name, exact, rounded in (("short-margin", "short", "ramp"),
                                 ("lower-margin", "ramp", "full"),
                                 ("upper-margin", "ramp", "zero")):
        assert probe.exact_branch(rows[name]) == exact
        assert probe.staged(rows[name])[0] == rounded
        with pytest.raises(ValueError):
            probe.smooth(rows[name])


def test_independent_derivatives_and_permutations():
    rows = dict(probe.cases())
    for name in ("general", "skew"):
        row = rows[name]
        _, values = probe.staged(row)
        assert values == pytest.approx(probe.smooth(row), abs=5e-14, rel=0.)
        words = list(map(word, values))
        probe.check(row, " ".join(map(str, words)))
        for i, j in combinations(range(10), 2):
            wrong = words.copy()
            wrong[i], wrong[j] = wrong[j], wrong[i]
            with pytest.raises(ValueError):
                probe.check(row, " ".join(map(str, wrong)))
        for wrong in (words[:-1], words + [0], [words[0] ^ 1, *words[1:]]):
            with pytest.raises(ValueError):
                probe.check(row, " ".join(map(str, wrong)))
