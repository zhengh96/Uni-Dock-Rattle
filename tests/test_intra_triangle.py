"""The triangular scan must preserve original indices and first-index order."""
from itertools import combinations, product
from pathlib import Path


def test_masked_staircase_keeps_original_slots():
    for n in range(8):
        for mask in product((False, True), repeat=n):
            ids = [i for i in range(n) if mask[i]]
            for keep in (lambda i, j: True, lambda i, j: (3*i + j) % 4 == 1):
                expected = [(i, j) for i, j in combinations(ids, 2) if keep(i, j)]
                nested = [(i, j) for i in range(n) if mask[i]
                          for j in range(i+1, n) if mask[j] and keep(i, j)]
                assert nested == expected == sorted(set(expected))
    # Reindexing heavy atoms changes endpoint identity. Iterating j first
    # preserves the set but swaps (0, 5) with (2, 3).
    ids = [0, 2, 3, 5]
    expected = list(combinations(ids, 2))
    transposed = sorted(expected, key=lambda k: k[1])
    assert expected != transposed and set(expected) == set(transposed)
    assert expected != list(combinations(range(len(ids)), 2))


def test_pair_order_changes_represented_score():
    def score(terms):
        total = 0.
        for x in terms:
            total += x
        return total

    assert score([1., 2.**-53, -1.]) == 0
    assert score([1., -1., 2.**-53]) == 2.**-53


def test_triangle_theorems():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    text = (src / "IntraTriangle.antt").read_text()
    for name in ("sound", "complete", "ordered", "unique", "roster", "sparse"):
        assert f"pub {name} " in text
