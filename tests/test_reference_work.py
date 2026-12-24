"""Synthetic counter traces and exact-source rewrite checks. No docking."""
from shutil import copytree
import re
import struct

import pytest


def bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


ONE, TWO = bits(1), bits(2)
# Ten rejected evaluations, followed by a rollback. The old gradient
# criterion ends this optimizer *after* the last rejected pose is copied.
EXHAUST = f"11 1 10 10 1 0 1 {ONE} {TWO} {ONE} 10"
EXPIRED = f"1 0 0 0 0 1 0 {ONE} {ONE} {ONE}"
LIMIT = f"6 5 5 0 0 0 0 {ONE} 0 0 0 0 0 0 0"


def sample():
    rows = ["reference1 1234567 47 64 20 24 5 2"]
    for chain in range(64):
        rows.append(f"chain {chain} 0 20 20 20 0")
        for step in range(20):
            rows.append(f"proposal {chain} {step} {ONE} 0 1 {int(step == 0)} {ONE} {EXHAUST}")
    return rows + [f"refine 7 0 0 {LIMIT}", f"refine 1 1 0 {EXPIRED}", "end"]


def test_preserve_exhaustion_prior_gradient_rollback_and_refinement():
    from bench.reference_work import parse
    report = parse("\n".join(sample()) + "\n")
    search = report["search_totals"]
    assert search["proposals"] == search["prechecks"] == search["rollbacks"] == 1280
    assert search["evaluations"] == 1280 * 11
    assert search["attempts"] == search["rejected_energy"] == 1280 * 10
    assert search["exhaustions"] == search["prior_gradient"] == 1280
    assert search["at_limit"] == 0
    assert search["mutations"] == 1280
    assert [r["chain"] for r in report["refinement"]] == [7, 1]
    assert report["refine_totals"]["evaluations"] == 7
    assert report["refine_totals"]["bfgs_deadlines"] == 1
    assert report["refine_totals"]["at_limit"] == 1
    assert report["refine_totals"]["proposals"] == 2


@pytest.mark.parametrize("rejections", [0, 1, 9])
def test_mid_line_deadline_and_next_outer_check_are_distinct(rejections):
    from bench.reference_work import parse
    rows = sample()
    n = rejections
    last = ONE if n else 0
    rows[1:22] = ["chain 0 0 1 1 1 1",
                  f"proposal 0 0 {ONE} 0 1 1 {last} {1+n} 1 {n} {n} 0 1 0 {ONE} {last} {last} {11+n}"]
    data = parse("\n".join(rows))
    assert data["chains"][0]["proposals"][0]["evaluations"] == 1 + n
    totals = data["search_totals"]
    assert totals["mc_deadlines"] == totals["line_deadlines"] == totals["bfgs_deadlines"] == 1
    assert totals["proposals"] == 1261
    assert totals["empty_lines"] == int(not n)


def test_clash_precheck_is_not_a_local_evaluation():
    from bench.reference_work import parse
    rows = sample()
    rows[0] = "reference1 1234567 600 64 20 208 5 2"
    high = bits(1001.)
    rows[1:22] = ["chain 0 0 1 1 1 1", f"proposal 0 0 {high} 1 1 1 {high} 0 0 0 0 0 0 0 0 0 0"]
    totals = parse("\n".join(rows))["search_totals"]
    assert totals["skipped"] == 1 and totals["prechecks"] == 1261
    assert totals["evaluations"] == 1260 * 11
    rows[2] = rows[2].replace(str(high), str(bits(1000.)))
    with pytest.raises(ValueError):
        parse("\n".join(rows))


def test_no_optimizer_does_not_erase_zero_totals():
    from bench.reference_work import parse
    rows = [sample()[0]] + [f"chain {i} 0 0 0 0 1" for i in range(64)] + sample()[-3:]
    totals = parse("\n".join(rows))["search_totals"]
    assert totals["mc_deadlines"] == 64
    assert totals["proposals"] == totals["rejected_energy"] == totals["at_limit"] == 0


def test_strict_downhill_cannot_be_rejected():
    from bench.reference_work import parse
    rows = sample()
    rows[3] = f"proposal 0 1 {ONE} 0 0 0 0 2 1 1 0 1 0 0 {ONE} 0 0 0"
    with pytest.raises(ValueError):
        parse("\n".join(rows))


@pytest.mark.parametrize("i,old,new", [
    (0, " 24 ", " 23 "), (0, " 64 ", " 63 "), (0, " 5 ", " 6 "),
    (1, " 0 0 ", " 0 1 "), (1, " 20 20 ", " 20 19 "), (1, " 20 0", " 20 1"),
    (2, " 11 ", " 10 "), (2, " 10 10 ", " 10 9 "), (2, " 10 10 ", " 11 10 "),
    (2, " 1 0 1 ", " 1 1 1 "), (2, " 1 0 1 ", " 1 0 0 "),
    (2, " 10 10 1 ", " 10 10 0 "), (2, " 11 1 ", " 11 2 "),
    (2, "proposal 0 0", "proposal 0 1"), (2, " 0 1 1 ", " 0 0 1 "),
    (2, str(ONE), str(bits(float("inf")))), (3, " 0 1 0 ", " 0 1 1 "),
    (-3, "refine 7", "refine 64"), (-2, "refine 1 ", "refine 7 "),
    (-2, " 1 0 0 ", " 1 0 1 "), (-1, "end", "end\nend"),
])
def test_wrong_counter_order_or_stop(i, old, new):
    from bench.reference_work import parse
    rows = sample()
    assert old in rows[i]
    rows[i] = rows[i].replace(old, new, 1)
    with pytest.raises(ValueError):
        parse("\n".join(rows))


def test_observer_binds_sources_and_preserves_original_checks(tmp_path, upstream):
    from bench.reference_work import instrument
    source = upstream / "unidock/unidock_engine/src/cpu"
    dest = tmp_path / "cpu"
    instrument(source, dest)
    assert sorted(p.name for p in dest.iterdir()) == [
        "bfgs_cpu.cpp", "mc_cpu.cpp", "optimize_cpu.cpp", "reference_work.h"]
    for name in ("mc_cpu.cpp", "bfgs_cpu.cpp", "optimize_cpu.cpp"):
        before, after = (p.joinpath(name).read_text() for p in (source, dest))
        calls = (r"\b(?:rng\.\w+|\w*rand\w*|CPURandom rng|mutate_pose_cpu|pose_deadline_exceeded|"
                 r"set_pose_deadline|steady_clock::now|cal_e_grad_cpu|cal_e_f_cpu|std::sqrt)\([^)]+\)|"
                 r"\b(?:rng\.uniform|pose_deadline_exceeded|steady_clock::now)\(\)")
        assert re.findall(calls, before) == re.findall(calls, after)
        assert "fopen" not in after
    bfgs = (dest / "bfgs_cpu.cpp").read_text()
    assert bfgs.count("++rw::current->evaluations") == 2
    assert bfgs.index("++rw::current->steps") < bfgs.index("std::sqrt(gg)")
    assert "rw::finish" in (dest / "optimize_cpu.cpp").read_text()
    with pytest.raises(FileExistsError):
        instrument(source, dest)
    other = copytree(source, tmp_path / "other")
    (other / "bfgs_cpu.h").write_text("different line search")
    with pytest.raises(ValueError):
        instrument(other, tmp_path / "changed")
    assert not (tmp_path / "changed").exists()
