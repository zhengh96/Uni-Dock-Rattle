import itertools
import random

import pytest

from bench.screen import metrics, summarize


def test_perfect_and_reversed():
    rows = [(i, int(i < 10)) for i in range(200)]
    perfect = metrics(rows)
    assert perfect["auroc"] == perfect["average_precision"] == 1
    assert perfect["top_0.5pct"]["expected_hits"] == 1
    assert perfect["top_5pct"]["ef"] == 20
    assert metrics([(-x, hit) for x, hit in rows])["auroc"] == 0


def test_uninformative_ranking_and_discrete_enrichment():
    rows = [(0, int(i < 10)) for i in range(219)]
    all_tied = metrics(rows)
    assert all_tied["auroc"] == 0.5
    assert all_tied["average_precision"] == 10/219
    assert all_tied["top_1pct"]["high_hits"] == 2
    assert all_tied["top_1pct"]["low_hits"] == 0
    assert all_tied["top_1pct"]["ef"] == 1
    assert all_tied["top_1pct"]["benchmark_denominator_ef"] == pytest.approx(200/219)
    assert metrics(rows[::-1]) == all_tied


def test_brute_force_concordance_and_ties():
    rng = random.Random(631)
    for _ in range(100):
        positive = [rng.randrange(5) for _ in range(7)]
        negative = [rng.randrange(5) for _ in range(27)]
        pairs = list(itertools.product(positive, negative))
        expected = sum((p < n) + 0.5*(p == n) for p, n in pairs)/len(pairs)
        assert metrics([(v, 1) for v in positive] + [(v, 0) for v in negative])["auroc"] == expected
    rows = [(-2, 1), (-2, 0), (-2, 0)] + [(-1, 0)]*17
    assert metrics(rows)["top_5pct"]["expected_hits"] == pytest.approx(1/3)


def test_duplicate_and_conflict_are_explicit():
    data = {i: dict(label="actives" if hit else "inactives", structure=s, affinity=v)
            for i, (s, hit, v) in enumerate([("a", 1, -1), ("a", 1, -5), ("b", 0, -2),
                                              ("c", 1, -4), ("c", 0, -6)])}
    stats = summarize(data, "affinity")
    assert stats["all_records"]["total"] == 5
    assert stats["unique_nonconflicting"]["total"] == 2
    assert stats["unique_nonconflicting"]["auroc"] == 1.0
    assert stats["conflicting_structures"] == ["c"]


@pytest.mark.parametrize("bad", [False, "0", None, float("inf"), float("nan")])
def test_saved_scores_are_finite_numbers_even_when_the_rank_is_unchanged(bad):
    data = {"a": dict(label="actives", structure="a", affinity=bad),
            "b": dict(label="inactives", structure="b", affinity=1.)}
    with pytest.raises(ValueError):
        summarize(data, "affinity")


@pytest.mark.parametrize("rows", [[], [(1, 0)], [(1, 1)], [(float("nan"), 1), (1, 0)]])
def test_invalid_panel(rows):
    with pytest.raises(ValueError):
        metrics(rows)
