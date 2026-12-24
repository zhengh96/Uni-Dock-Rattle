"""Small witnesses for final-pose priority, independent of docking workloads."""
from itertools import permutations
from math import inf, nextafter
from pathlib import Path

import pytest

from bench.retention_selection import Row, choose, probe


def rows(*x):
    return [Row((value,)) for value in x]


def test_rejected_pose_does_not_occlude_or_spend_quota():
    # Both pre-truncation and blocking by all earlier poses lose occurrence 2.
    assert choose(rows(0, 0.75, 1.5), 2) == [0, 2]
    # The third occurrence is exactly one radius away from the first.
    assert choose(rows(0, 0.75, 1.), 2) == [0, 2]
    # A maximum-cardinality independent set would be [1, 2].
    assert choose(rows(0, -0.75, 0.75), 2) == [0]


def test_ties_zeros_and_bias_use_final_priority():
    data = [Row((1,), (0.,) * 4), Row((2,), (-0.,) * 4), Row((3,), (0., 3., 0., -4.))]
    assert choose(data, 3) == [2, 1, 0]
    assert choose(data, 3, external=True) == [0, 1, 2]
    assert choose(rows(1, 1, 1), 2, radius=0) == [0, 1]
    assert choose(rows(1, 1, 1), 0) == []
    assert choose(rows(), 2) == []


def test_strict_exact_boundary_and_mask():
    for x, expected in [(nextafter(1., 0.), [0]), (1., [0, 1]), (nextafter(1., inf), [0, 1])]:
        assert choose(rows(0, x), 2) == expected
    pair = [Row((0., 0.)), Row((1., 1.))]
    assert choose(pair, 2, mask=(0, 1)) == [0, 1]
    assert choose(pair, 2, mask=()) == [0]
    # A tiny strict deficit in the second square vanishes in a rounded sum.
    four = [Row((0.,) * 4), Row((1., 1., 1., nextafter(1., 0.)))]
    assert sum(x*x for x in four[1].xyz) == 4.
    assert choose(four, 2, mask=(0, 1, 2, 3)) == [0]


@pytest.mark.parametrize("kwargs", [{"limit": -1}, {"limit": 2, "radius": inf},
                                    {"limit": 2, "mask": (-1,)}])
def test_reject_out_of_scope(kwargs):
    with pytest.raises(ValueError):
        choose(rows(0, 1), **kwargs)


def test_real_rank_poses_in_dev_preview(tmp_path):
    cases = [(rows(*p), n, 1., (0,), False)
             for p in permutations((0., 0.75, 1.5, 2.25)) for n in range(5)]
    ranked = [Row((0.,), (0.,) * 4), Row((0.5,), (-0.,) * 4),
              Row((3.,), (4., -1., 1., -5.)), Row((3.2,), (1., -1., 0., 0.))]
    cases.extend((ranked, 4, 1., (0,), external) for external in (True, False))
    cases.extend((rows(1., 1., 1.), 2, radius, (0,), False) for radius in (0., -1.))
    cases.append((rows(0., 2., 4.), 3, 1., (), False))
    cases.append((rows(0., 0.75, 1.), 2, 1., (0,), False))
    cases.append(([Row((0.,) * 4), Row((1., 1., 1., nextafter(1., 0.)))],
                  2, 1., (0, 1, 2, 3), False))
    cases.extend(([Row((0., 0.)), Row((1., x))], 2, 1., (0, 1), False)
                 for x in (nextafter(1., 0.), 1., nextafter(1., inf)))
    # Selecting the first N atoms or deduplicating repeated indices changes
    # which side of the strict distance threshold these examples occupy.
    cases.extend([([Row((0., 0.)), Row((0., 1.))], 2, 1., (1,), False),
                  ([Row((0., 0.)), Row((0., 1.25))], 2, 1., (1, 1, 0), False)])
    for records, limit, radius, mask, external in cases[-2:]:
        assert choose(records, limit, radius, mask, external) == [0, 1]
    assert probe(tmp_path, cases) == [choose(*case) for case in cases]


def test_proof_entry():
    source = Path(__file__).resolve().parents[1] / "roundoff/src/RetentionSelection.antt"
    from scripts.proof_audit import MUTATIONS

    assert "pub mod RetentionSelection" in source.with_name("Lib.antt").read_text().splitlines()
    controls = [name.rsplit(".", 1)[1] for kind, name, *_ in MUTATIONS
                if kind == "roundoff" and name.startswith("DockRoundoff.RetentionSelection.")]
    assert sorted(controls) == ["best", "contacts", "prefix", "refill", "select", "step", "unique"]
    text = source.read_text()
    for name in ("best", "unique", "prefix", "select", "refill"):
        assert f"pub {name} :" in text
