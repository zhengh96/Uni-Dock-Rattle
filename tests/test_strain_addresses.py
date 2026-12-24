"""Adversarial model for torsion::apply_row with a gradient buffer."""

from pathlib import Path
from struct import pack

import pytest


ZERO = (0.0, 0.0, 0.0)
QUAD = (2, 0, 3, 1)
WRITES = [(i, ZERO) for i in QUAD]
ROOT = Path(__file__).resolve().parents[1]


def words(triple):
    return pack(">ddd", *triple)


def replay(initial, groups):
    field = [words(t) for t in initial]
    for group in groups:
        for address, triplet in group:
            field[address] = words(triplet)
    return field


def expected(sources, rows):
    """Independently replay original IDs, read indices and returned words."""
    result = []
    for ids, row in zip(sources, rows, strict=True):
        group = []
        if row is not None:
            for i, (read, triplet) in zip(ids, row, strict=True):
                if i != read:
                    raise ValueError("read address")
                group.append((i, words(triplet)))
        result.append(group)
    return result


def logged(groups):
    return [[(i, words(x)) for i, x in group] for group in groups]


@pytest.mark.parametrize("bad", [
    [[], WRITES[:-1]],
    [[], WRITES[:-1] + [(4, ZERO)]],
    [[], WRITES[1:] + WRITES[:1]],
    [[], WRITES + WRITES[-1:]],
    [WRITES[:1], WRITES[1:]],
    [WRITES],
])
def test_identical_zero_field_does_not_certify_stores(bad):
    initial = [ZERO] * 5
    good = [[], WRITES]
    plan = expected([(1, 2, 3, 4), QUAD], [None, WRITES])
    assert logged(good) == plan
    assert replay(initial, good) == replay(initial, bad)
    assert logged(bad) != plan


def test_old_symmetric_field_cannot_identify_a_read():
    altered = WRITES[:-1] + [(4, ZERO)]
    assert replay([ZERO] * 5, [WRITES]) == replay([ZERO] * 5, [altered])
    with pytest.raises(ValueError, match="read address"):
        expected([QUAD], [altered])


def test_last_overwrite_hides_a_wrong_zero_sign():
    first = WRITES[:1] + [(0, (-0.0, 0.0, 0.0))] + WRITES[2:]
    correct = [first, WRITES]
    wrong = [WRITES, WRITES]
    assert correct == wrong
    assert replay([ZERO] * 4, correct) == replay([ZERO] * 4, wrong)
    assert expected([QUAD, QUAD], correct) != logged(wrong)


def test_repeated_site_uses_the_stored_triplet_in_axis_order():
    initial = [ZERO] * 4
    first = [(2, (1.0, 2.0, -3.0)), *WRITES[1:]]
    second = [*WRITES[1:], (2, (1.0, 2.0, 0.0))]
    observed = [first, [], second]
    sources = [QUAD, QUAD, (0, 3, 1, 2)]
    assert logged(observed) == expected(sources, [first, None, second])
    assert replay(initial, observed)[2] == words((1.0, 2.0, 0.0))
    for wrong in ((2.0, 1.0, -3.0), (0.0, 0.0, 0.0)):
        altered = [[(2, wrong), *WRITES[1:]], [], second]
        assert replay(initial, altered) == replay(initial, observed)
        assert logged(altered) != logged(observed)


def test_module_exposes_independent_store_replay():
    source = (ROOT / "roundoff/src/StrainAddresses.antt").read_text()
    for name in ("aligned", "routed", "finish", "witness", "wrong", "missing", "shifted"):
        assert f"pub {name} :" in source
    for item in ("Z.store", "X.final", "R.unpack", "R.history", "X.ordered", "T.penalties"):
        assert item in source
