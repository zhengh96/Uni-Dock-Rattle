import pytest

from bench.consistency import distribution


def test_hits_across_seeds_are_attached_to_the_same_system():
    rows = {}
    for name, values in {"A": [1., 2., 2.], "B": [2., 1., 2.],
                         "C": [3., 3., 3.], "D": [0., 1., 1.5]}.items():
        for seed, v in enumerate(values):
            rows[f"T/{name}/{seed}"] = dict(seed=seed, initial_rmsd=3., poses=[dict(rmsd=v)])
    rows["T/C/2"] = dict(seed=2, initial_rmsd=3., error="missing")
    report = distribution(rows, [0, 1, 2])
    assert report["top1"] == {"hits": [2, 2, 1], "systems": [1, 2, 0, 1]}
    assert report["errors"] == [0, 0, 1]
    rows["T/A/1"]["poses"].append(dict(rmsd=1.2))
    assert distribution(rows, [0, 1, 2])["top5"]["systems"] == [1, 1, 1, 1]
    with pytest.raises(ValueError, match="initial"):
        distribution(rows | {"T/A/0": dict(rows["T/A/0"], initial_rmsd=4.)}, [0, 1, 2])
    del rows["T/B/1"]
    with pytest.raises(ValueError, match="seed"):
        distribution(rows, [0, 1, 2])


def test_seed_integrity_and_nonfinite_coordinates():
    trial = dict(seed=0, initial_rmsd=2., poses=[dict(rmsd=1.)])
    for seeds in ([0, 0], [False], [], [0.0]):
        with pytest.raises(ValueError, match="seed"):
            distribution({"T/C/0": trial}, seeds)
    for v in (float("nan"), -1., True):
        with pytest.raises(ValueError, match="initial"):
            distribution({"T/C/0": dict(trial, initial_rmsd=v)}, [0])
    with pytest.raises(ValueError, match="seed"):
        distribution({"T/C/00": trial}, [0])
