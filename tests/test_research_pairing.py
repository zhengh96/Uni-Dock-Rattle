"""Counterexamples to mismatched paired redocking summaries."""
from pathlib import Path

import pytest

from scripts import research as r


def example():
    return r.read(Path(".agents/skills/scientific-research-design/assets/plan.json"))


@pytest.mark.parametrize("bad", [
    {"seeds": [-1]}, {"seeds": [2**64]}, {"systems": ["1G9V", "Astex/1G9V"]},
    {"systems": ["Astex/1G9V", "CASF2016/1g9v"]},
    {"systems": ["Astex/1G9V"], "accessed": ["1g9v"], "mode": "confirmatory"},
    {"systems": ["Astex/1G9V"], "accessed": ["CASF2016/1g9v"], "mode": "confirmatory"},
    {"systems": ["../case"]}, {"systems": ["Astex/"]}, {"dataset": "missing"},
    {"mode": "confirmatory", "systems": ["Blind/1ABC"]},
])
def test_plan_aliases_and_incomplete_confirmation(bad):
    with pytest.raises(ValueError):
        r.design(dict(example(), **bad))


def test_paired_failures_are_observable():
    plan = example()
    rows = [dict(arm=a, system=x, seed=s, status="ok", hit=False)
            for x in plan["systems"] for s in plan["seeds"]
            for a in ("reference", "candidate")]
    assert r.pairs(plan, rows)["complete"]
    rows[0]["status"] = "timeout"
    rows[1]["status"] = "failed"
    counts = r.pairs(plan, rows)
    assert not counts["complete"]
    assert counts["status"]["reference"]["timeout"] == 1
    assert counts["status"]["candidate"]["failed"] == 1
    assert counts["hits"]["reference"] == (0, 3)


def test_wrong_endpoint_or_ledger_digest(tmp_path):
    import json
    plan = example()
    data = tmp_path/"outcomes.json"
    rows = [dict(arm=a, system=x, seed=s, status="ok", hit=False)
            for x in plan["systems"] for s in plan["seeds"]
            for a in ("reference", "candidate")]
    digest = "a"*64
    envelope = dict(plan_sha256=digest, endpoint=plan["endpoint"], rows=rows)
    data.write_text(json.dumps(envelope))
    ledger = r.sha(data)
    assert r.checked_pairs(plan, digest, data, ledger)["complete"]
    with pytest.raises(ValueError):
        r.checked_pairs(plan, "b"*64, data, ledger)
    data.write_text(json.dumps(dict(envelope, endpoint="RMSD only")))
    for expected in (ledger, r.sha(data)):
        with pytest.raises(ValueError):
            r.checked_pairs(plan, digest, data, expected)
