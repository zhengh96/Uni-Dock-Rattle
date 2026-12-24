"""RANKOUTPUT01. Carry chain labels through separate host probes."""
from pathlib import Path
import subprocess

from bench.final_order import Panel, Pose as Ranked, key, winners
from bench.shortlist_tail import Case, Pose, bits, choose, line
from tests.test_final_order import build
from tests.test_shortlist_tail import development


def test_rank_output_surface():
    source = Path("roundoff/src/RankOutput.antt").read_text()
    for name in ("handoff", "partition", "ancestry", "witness"):
        assert source.count(f"pub {name} :") == 1


def run(program, rows):
    proc = subprocess.run([program], input=b"".join(rows), capture_output=True,
                          check=True, timeout=60)
    assert not proc.stderr
    return [list(map(int, row.split())) for row in proc.stdout.splitlines()]


def test_two_pass_origin(tmp_path):
    # Unique markers survive sorting. Site 0 supplies the clustering mask,
    # the second heavy site controls the centroid independently.
    rows = tuple(Pose(i, float(j), x, x if i == 0 else -x)
                 for j, (i, x) in enumerate(zip((4, 7, 0, 6, 5, 1, 2, 3),
                                                (0., .75, 3., -2., 5., 7., 9., 11.),
                                                strict=True)))
    requests, cases = [], []
    for order in (rows, rows[::-1]):
        for start in range(len(order)):
            group = order[start:] + order[:start]
            for width in (5., 0.):
                cases.append(Case(group, True, 5, 2, width, 1.))
                requests.append(line([1, 5, 2, bits(width), bits(1.), len(rows),
                                      *(w for p in group for w in p.fields())]))
    search, _ = development(tmp_path / "first")
    second, expected = [], []
    for case, result in zip(cases, run(search, requests), strict=True):
        pool = choose(case)
        assert pool == ([4, 6, 5, 1] if case.width else [4])
        lookup = {p.chain: p for p in case.states}
        assert result == [len(pool), *(w for i in pool for w in lookup[i].fields())]
        for endpoint in (.75, 1.):
            # Synthetic tags in the ring field. Final words are supplied
            # independently, as if placement and scoring had completed.
            assigned = {4: (-2., 1.), 6: (0., 0.), 5: (endpoint, 0.), 1: (2., 2.)}
            poses = tuple(Ranked(i, assigned[i][0], (assigned[i][1], 0., 0., 0.))
                          for i in result[1::4])
            indices = winners(Panel(poses, 2, 1.))
            keep = [poses[i] for i in indices]
            ids = [p.tag for p in keep]
            assert ids == ([6, 4 if endpoint < 1. else 5] if case.width else [4])
            assert indices != ids
            if case.width:
                reordered = tuple(sorted(poses, key=lambda p: p.tag))
                wrong = winners(Panel(reordered, 2, 1.))
                assert [reordered[i].tag for i in wrong] != ids
            second.append(line([2, bits(1.), 0, 1, len(poses),
                                *(w for p in poses for w in (p.tag, bits(p.x), *map(bits, p.terms)))]))
            expected.append([len(ids), *(bits(x) for p in keep
                                         for x in (p.tag, p.x, *p.terms, key(p)))])
    program, _ = build(tmp_path / "final")
    assert len(expected) == 64
    assert run(program, second) == expected
