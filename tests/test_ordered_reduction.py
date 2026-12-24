"""Make every distinct signed, repeated, cancellation-prone input reach the probe."""
from itertools import permutations

from bench.check_reduction import rows, word


def test_both_orders_and_all_distinct_repeated_permutations():
    terms = (-5., 10., -2.**-54, 10., -5.)
    required = {tuple(map(word, p)) for p in permutations(terms)}
    assert len(required) == 30
    assert required <= {tuple(map(word, row)) for row in rows() if len(row) == len(terms)}
