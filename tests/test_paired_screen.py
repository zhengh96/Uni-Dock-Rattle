from argparse import Namespace
from contextlib import nullcontext
from copy import deepcopy

import numpy as np
import pytest

from bench.paired_screen import draws, matched, ranking, summarize_deltas, weighted
from bench.screen import metrics, summarize


def direct(scores, hits, multiplicity):
    panel = [(s, h) for s, h, count in zip(scores, hits, multiplicity, strict=True)
             for _ in range(count)]
    m = metrics(panel)
    return [m["auroc"], m["average_precision"],
            *(m[f"top_{f}pct"]["ef"] for f in ("0.5", "1", "5"))]


def test_weighted_ranking_matches_literal_repetition_with_ties_and_omissions():
    rng = np.random.default_rng(19)
    for n in [218, 377]:
        scores = rng.integers(-4, 15, size=n).tolist()
        hits = rng.integers(0, 2, size=n).tolist()
        w = rng.integers(0, 5, size=(29, n))
        w[0] = 1
        w[1, np.argsort(scores)[:10]] = 0
        expected = [direct(scores, hits, row) for row in w]
        np.testing.assert_allclose(weighted(ranking(scores, hits), w), expected, rtol=2e-14, atol=2e-14)


@pytest.mark.parametrize("bad", [[0]*240, [1, -1]*120, [1, 1.5]*120, [1]*239, [1, 0]*120])
def test_invalid_draws_fail(bad):
    with pytest.raises(ValueError):
        weighted(ranking(range(240), [1, 0]*120), np.array([bad]))


def test_common_structures_share_weights_and_singletons_remain():
    strata = {"s1": (1, 1), "s2": (1, 1), "s3": (1, 0), "s4": (0, 1)}
    a = np.vstack(list(draws(strata, 91, 7)))
    b = np.vstack(list(draws(dict(reversed(list(strata.items()))), 91, 7)))
    np.testing.assert_array_equal(a, b)
    assert a.shape == (91, 4)
    assert set(a[:, 0]) == {0, 1, 2}
    assert np.all(a[:, 0] + a[:, 1] == 2)
    assert np.all(a[:, 2:] == 1)


def panel():
    return {str(i): dict(label="actives" if i < 12 else "inactives",
                         original=str(i), structure=str(i), pose=i, affinity=-i, poses=1)
            for i in range(220)}


def entry(records):
    return dict(records=records,
                summary={k: summarize(records, k) for k in ("pose", "affinity")})


@pytest.mark.parametrize("count", [11, 0, -1, True, 1.0, None])
def test_one_ligand_outside_screening_pose_budget_invalidates_pair(count):
    source = panel()
    left, right = entry(source), entry(deepcopy(source))
    right["records"]["0"]["poses"] = 10
    matched(source, left, right)
    right["records"]["0"]["poses"] = count
    with pytest.raises(ValueError):
        matched(source, left, right)


def test_numeric_zero_cannot_be_replaced_by_a_boolean_in_a_saved_summary():
    source = panel()
    arm = entry(source)
    assert arm["summary"]["affinity"]["all_records"]["auroc"] == 0
    arm["summary"]["affinity"]["all_records"]["auroc"] = False
    with pytest.raises(ValueError, match="summary"):
        matched(source, entry(source), arm)


def test_float_seed_in_report_header_cannot_match_integer_trial_keys(tmp_path, monkeypatch):
    from bench import paired_screen
    from bench.run import digest, save

    source, a, _ = studies()
    manifest, arm = tmp_path / "manifest.json", tmp_path / "arm.json"
    save(dict(archive=paired_screen.SHA, errors={}, systems={
        group: dict(molecules=records) for group, records in source.items()}), manifest)
    save(dict(archive=paired_screen.SHA, failures={}, manifest=digest(manifest),
              seeds=[1234567.0, 20261219, 77237], results=a), arm)
    # Isolate report validation from reading the molecular archive and resampling.
    monkeypatch.setattr(paired_screen, "archive", lambda _: nullcontext())
    monkeypatch.setattr(paired_screen, "identities", lambda *_: None)
    monkeypatch.setattr(paired_screen, "compare", lambda *_: pytest.fail("invalid seed reached bootstrap"))
    with pytest.raises(ValueError, match="study"):
        paired_screen.run(Namespace(manifest=manifest, archive=None, groups=list(source),
                                    reference=arm, candidate=arm, out=tmp_path / "out.json"))


@pytest.mark.parametrize("field", ["label", "structure", "original", "poses", "affinity", "summary"])
def test_reject_changed_pair_or_stale_summary(field):
    r = panel()
    source = {k: {f: v[f] for f in ("label", "original", "structure")} for k, v in r.items()}
    b = deepcopy(entry(r))
    if field == "summary":
        b["summary"]["pose"]["all_records"]["auroc"] = 0.123
    else:
        b["records"]["2"][field] = {"poses": 0, "affinity": float("nan")}.get(field, "bad")
    with pytest.raises(ValueError):
        matched(source, entry(r), b)
    del r["2"]
    with pytest.raises(ValueError):
        matched(source, entry(r), entry(r))


def test_paired_summary_uses_empirical_inverse_cdf():
    x = np.arange(1, 201).reshape(40, 5)
    m = summarize_deltas(np.ones(5), np.zeros(5), x)
    assert m["auroc"] == dict(reference=1, candidate=0, delta=-1,
                              percentile95=[1, 191], one_sided_lower95=6)


def studies():
    left = panel()
    left["219"]["structure"] = "0"
    left["218"]["structure"] = "217"
    right = deepcopy(left)
    for item in right.values():
        item["affinity"] *= -1
    groups = ["D4", "sigma2"]
    seeds = [1234567, 20261219, 77237]
    source = {g: {k: {f: r[f] for f in ("original", "structure", "label")}
                  for k, r in left.items()} for g in groups}
    a = {f"{g}/{s}": entry(left) for g in groups for s in seeds}
    b = {**a, "D4/1234567": entry(right), "sigma2/1234567": entry(right)}
    return source, a, b


def test_multitarget_comparison_and_sensitivity():
    from bench.paired_screen import compare

    source, a, b = studies()
    r = compare(source, a, b, 40)
    assert r["structures"] == 218
    for mode in ("all_records", "unique_nonconflicting"):
        d = r["groups"]["D4"][mode]
        assert d == r["groups"]["sigma2"][mode]
        assert d == r["mean"][mode]
        assert d["affinity"]["auroc"]["delta"] == pytest.approx(1/3)
        assert d["affinity"]["auroc"]["percentile95"] == pytest.approx([1/3, 1/3])
        assert d["pose"]["ef_5pct"]["percentile95"] == [0, 0]
    assert r["groups"]["D4"]["all_records"] != r["groups"]["D4"]["unique_nonconflicting"]


def test_study_requires_every_predeclared_seed_even_if_both_arms_omit_it():
    from bench.paired_screen import compare

    source, a, b = studies()
    del a["D4/1234567"], b["D4/1234567"]
    with pytest.raises(ValueError, match="seed"):
        compare(source, a, b, 10)


def test_identity_control_rejects_a_spurious_interval_even_at_zero_point_difference():
    from bench.paired_screen import compare
    from bench.screen_control import require_null

    source, a, _ = studies()
    r = compare(source, a, a, 11)
    assert require_null(r) == 60
    r["mean"]["unique_nonconflicting"]["pose"]["average_precision"]["percentile95"][1] = 1e-20
    with pytest.raises(ValueError, match="nonzero"):
        require_null(r)
