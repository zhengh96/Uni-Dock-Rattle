"""COST01. Count work inside real shortlist calls, including failure paths."""
from struct import pack

import pytest


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    from bench.shortlist_cost import compare

    return compare(tmp_path_factory.mktemp("cost") / "trace")


def test_bounded_work(runs):
    base, bounded = runs["base"], runs["bounded"]
    for label in ("apart", "boundary"):
        assert base[label].pairs == base[label].separations == 2016
        assert bounded[label].pairs == bounded[label].separations == 45
        assert bounded[label].checks == 64
        assert bounded[label].ids == list(range(10))
    assert (base["boundary"].exact, bounded["boundary"].exact) == (63, 9)
    assert (base["dense"].pairs, bounded["dense"].pairs) == (63, 63)
    assert bounded["dense"].checks == 64
    assert bounded["dense"].ids == [0]
    assert bounded["refill"].ids == [0, 2]
    assert bounded["refill"].pairs == 2


def test_outcomes_and_negative_controls(runs):
    base, bounded, unsafe = runs["base"], runs["bounded"], runs["unsafe"]
    assert base.keys() == bounded.keys() == unsafe.keys()
    for name, row in base.items():
        other = bounded[name]
        assert row.result == other.result, name
        assert row.refines == other.refines, name
        assert other.pairs <= row.pairs and other.separations <= row.separations
        assert other.exact <= row.exact
    assert base["inner"].ids == base["reverse"].ids == [1]
    assert base["failure"].result == "none" and base["failure"].refines == 2
    assert base["invalid"].result == "mask-panic"
    assert base["empty"].result == "none"
    assert base["zero-quota"].ids == []
    assert base["pool"].ids == [0, 1, 2]
    assert base["short"].result == "mask-panic"
    assert base["short"].pairs == 4 and bounded["short"].checks == 4
    assert unsafe["short"].ids == [0, 1]
    for name in ("inner", "reverse", "failure", "invalid", "pool"):
        assert base[name].result != unsafe[name].result
        assert unsafe[name].ids == [0]
    assert bounded["empty-mask"].ids == [0]
    assert bounded["repeated"].ids == [0, 1]
    assert bounded["signed"].ids == [1]
    assert bounded["zero-radius"].separations == 0
    assert bounded["outside"].exact > 0
    assert bounded["nan"].ids == []
    assert bounded["full"].checks == 0


def test_reachable_one_step_reversal(runs):
    def bits(x):
        return int.from_bytes(pack(">d", x), "big")

    for arm in ("base", "bounded"):
        hit = runs[arm]["chains"]
        assert hit.refines == 2 and hit.ids == [1]
        assert list(map(int, hit.result.split()[3:5])) == [bits(0.), bits(0.)]
    unsafe = runs["unsafe"]["chains"]
    assert unsafe.refines == 1 and unsafe.ids == [0]
    assert list(map(int, unsafe.result.split()[3:5])) == [bits(10.), bits(-2.)]


def test_reject_bad_ledger():
    from bench.shortlist_cost import LABELS, parse

    rows = [f"{name} 1 0 0 0 0 2 0 | none\n" for name in LABELS]
    good = "".join(rows)
    assert list(parse(good)) == LABELS
    for bad in (good + rows[-1], "", "".join(rows[1:]), "".join(reversed(rows)),
                good.replace("1 0 0", "-1 0 0", 1), good.replace("none", "ok 1 0", 1),
                good.replace("none", "ok 2" + " 0" * 16, 1)):
        with pytest.raises(ValueError):
            parse(bad)
