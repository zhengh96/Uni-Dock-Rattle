"""RANKTIE01. Synthetic priority, strict contact and quota controls."""
from fractions import Fraction
from itertools import permutations
from math import inf, nextafter
from pathlib import Path
import subprocess

from bench.shortlist_tail import Case, Pose, bits, choose, line
from tests.test_shortlist_tail import development


def fixture(negative=False, endpoint=1.):
    return tuple(Pose(i, -0. if negative and i == 1 else 0., x, 0.)
                 for i, x in enumerate((0., .75, endpoint, .5, 2., 2.25)))


def test_first_blockers_in_full_order():
    poses = fixture()
    full = choose(Case(poses, False, 6, 2, 0., 1.))
    assert full == [0, 2, 4]
    contacts = [[i for i in full if i < p.chain
                 and abs(Fraction(poses[i].x) - Fraction(p.x)) < 1]
                for p in poses]
    assert contacts == [[], [0], [], [0, 2], [], [4]]
    assert choose(Case(poses, False, 1, 2, 0., 1.)) == [0, 2]
    # Reversing the representatives changes the first blocker of 3.
    assert contacts[3][-1] != contacts[3][0] == 0
    # Stopping the scan early loses the only explanation for 5.
    assert set(contacts[5]).isdisjoint(full[:2])
    assert choose(Case(fixture(True), False, 2, 1, 0., 1.)) == [1, 4]
    for x, out in ((nextafter(1., 0.), [0, 4]), (nextafter(1., inf), [0, 2, 5])):
        assert choose(Case(fixture(endpoint=x), False, 6, 1, 0., 1.)) == out


def test_shortlist_contacts_and_quotas(tmp_path):
    program, _ = development(tmp_path)
    requests, expected = bytearray(), bytearray()

    def check(rows, pool, write):
        answer = choose(Case(rows, False, pool, write, 0., 1.))
        items = {p.chain: p for p in rows}
        requests.extend(line([0, pool, write, bits(0.), bits(1.), len(rows),
                              *(w for p in rows for w in p.fields())]))
        expected.extend(line([len(answer), *(w for i in answer for w in items[i].fields())]))

    for negative in (False, True):
        for rows in permutations(fixture(negative)):
            check(rows, 1, 2)
        for pool, write in ((2, 1), (0, 0), (1, 1), (1, 6)):
            check(fixture(negative)[::-1], pool, write)
    for x in (nextafter(1., 0.), nextafter(1., inf)):
        check(fixture(endpoint=x)[::-1], 6, 1)
    run = subprocess.run([program], input=requests, capture_output=True, check=True, timeout=60)
    (tmp_path / "request").write_bytes(requests)
    (tmp_path / "expected").write_bytes(expected)
    (tmp_path / "stdout").write_bytes(run.stdout)
    assert run.stderr == b""
    assert len(expected.splitlines()) == 1450
    assert run.stdout == expected


def test_capping_before_greedy_loses_a_distinct_tie(tmp_path):
    # Wrong host variant in a disposable export. The second raw state is
    # suppressed and cannot spend a seat. The endpoint must refill that seat.
    at = "let mut selected = cutoff.representatives(states,"
    program, _ = development(tmp_path, (at, "states.truncate(cfg.pool.max(cfg.write)); " + at))
    rows = fixture()
    request = line([0, 1, 2, bits(0.), bits(1.), len(rows),
                    *(w for p in rows for w in p.fields())])
    run = subprocess.run([program], input=request, capture_output=True, check=True, timeout=60)
    assert run.stderr == b""
    assert run.stdout == line([1, *rows[0].fields()])
    assert choose(Case(rows, False, 1, 2, 0., 1.)) == [0, 2]


def test_rank_tie_surface():
    source = Path("roundoff/src/RankTie.antt").read_text()
    for name in ("explain", "ranked", "shortlist", "unique", "determined", "overlap",
                 "example", "witness", "polarity"):
        assert source.count(f"pub {name} :") == 1
