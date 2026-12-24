"""Reject incomplete or spliced stages even when the final coordinates agree."""
import pytest

from bench import retention_rows
from bench.check_alignment import word


def record(stage, slot=0, index=0, energy=-1., x=1.):
    return (f"snapshot {stage} {slot} {index} {word(energy)} 1\n"
            f"xyz {word(x)} 0 0\n")


def parse(text):
    return retention_rows.read(text, atoms=1, heavy=[0], mask=[0], chains=2, pool=1, limit=1, window=5.)


def valid():
    return [record("chain"), record("chain", 1, 1, 1., 1.5),
            record("cluster"), record("refine", x=3.), record("pocket", x=3.),
            record("pool", x=3.), record("window", x=3.), record("rank", x=3.),
            record("distinct", x=3.), record("write", x=3.)]


def test_retained_and_refined_winner():
    rows = parse("".join(valid()))
    assert len(rows) == 9 and len(rows["chain"]) == 2
    assert rows["write"][0].xyz == ((3., 0., 0.),)


@pytest.mark.parametrize("index,item", [
    (0, record("chain", energy=float("nan"))), (0, record("chain", x=float("inf"))),
    (1, record("chain", 1, 0)), (1, record("chain", 1, 1, -2.)),
    (1, record("chain", 2, 1)), (1, ""), (2, ""), (2, record("cluster", x=3.)),
    (3, record("refine", index=1, x=3.)), (4, record("pocket", x=4.)),
    (5, record("pool", energy=-1.5, x=3.)), (6, record("window", x=2.)),
    (7, record("rank", x=4.)), (8, record("distinct", x=4.)),
    (9, record("write", x=2.)), (9, "snapshot write 0 0 0 1\n"),
    (9, record("write", x=3.)+"extra\n"),
])
def test_reject_broken_stream(index, item):
    rows = valid()
    rows[index] = item
    with pytest.raises(ValueError):
        parse("".join(rows))


def test_final_ranking_must_preserve_heavy_multiplicities():
    rows = valid()
    rows[1] = record("chain", 1, 1, 1., 2.)
    rows[2] += record("cluster", 1, 1, 1., 2.)
    for i, key in enumerate(("refine", "pocket", "pool", "window", "rank", "distinct"), 3):
        rows[i] += record(key, 1, 1, 1., 3. if key in ("rank", "distinct") else 2.)
    with pytest.raises(ValueError, match="heavy"):
        retention_rows.read("".join(rows), atoms=1, heavy=[0], mask=[0], chains=2, pool=2, limit=1, window=5.)


def response(x="3.0"):
    fields = ["-1"] + ["0"]*17 + ["1", "0", "0"]
    return f"poses 0 1\n{' '.join(fields)}\n{x} 0 0\n2 0 0 0 0\nnone\n"


def test_reconcile_observed_coordinates_with_wire_response():
    retention_rows.check_output(parse("".join(valid())), response(), heavy_count=1)


@pytest.mark.parametrize("bad", [response("3.001"), response("nan"), response() + "trailing",
                                 response().replace("-1 ", "1 "), response().replace("none", ""),
                                 response().replace("poses 0 1", "poses 0 2"), response("3.000000000000001")])
def test_reject_wire_change(bad):
    with pytest.raises(ValueError):
        retention_rows.check_output(parse("".join(valid())), bad, heavy_count=1)


def separated():
    rows = valid()
    rows[1] = record("chain", 1, 1, 1., 2.)
    rows[2] += record("cluster", 1, 1, 1., 2.)
    for pos, stage in enumerate(("refine", "pocket", "pool", "window", "rank", "distinct"), 3):
        rows[pos] += record(stage, 1, 1, 1., 2.)
    return rows


def test_boundary_representatives_survive_both_clusterings():
    retained = retention_rows.read("".join(separated()), atoms=1, heavy=[0], mask=[0], chains=2,
                                   pool=2, limit=1, window=5.)
    assert len(retained["cluster"]) == len(retained["distinct"]) == 2


@pytest.mark.parametrize("fault", ["early_delete", "late_delete", "duplicate", "pocket"])
def test_selection_cannot_drop_or_invent_poses(fault):
    rows = separated()
    pool = 2
    if fault == "early_delete":
        rows[2:] = valid()[2:]
        pool = 1
    elif fault == "late_delete":
        rows[8] = valid()[8]
    elif fault == "duplicate":
        rows[1] = record("chain", 1, 1, 1., 1.5)
        rows[2] = record("cluster") + record("cluster", 1, 1, 1., 1.5)
    else:
        rows[4:] = valid()[4:]
    with pytest.raises(ValueError):
        retention_rows.read("".join(rows), atoms=1, heavy=[0], mask=[0], chains=2,
                            pool=pool, limit=1, window=5.)
