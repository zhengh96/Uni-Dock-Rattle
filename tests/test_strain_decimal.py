"""Cross-check all real-valued targets, measured changes and error intervals."""
from fractions import Fraction as F
from hashlib import sha256
import json

import pytest

from bench.strain_decimal import selftest, require, ROSTERS


def test_independent_decimal_controls():
    selftest()


def check_component(component, ideal, actual, error):
    slack = F(1, 10**70)
    require(abs(F(component["actual"])-F(actual)) <= slack, "measured change")
    for key, center in (("target", ideal), ("error", error)):
        lo, hi = map(F, component[key])
        require(lo <= hi and lo-slack <= F(center) <= hi+slack, key)
    require(component["status"] == "covered" and F(component["error"][1]) <= F(component["budget"]),
            "insufficient allowance")


def test_wrong_reference_fails_even_with_spare_budget():
    point = dict(actual="1", target=["2","2"], error=["1","1"], status="covered", budget="10")
    check_component(point, 2, 1, 1)
    with pytest.raises(ValueError, match="target"):
        check_component(point, 3, 1, 2)
    with pytest.raises(ValueError, match="measured change"):
        check_component(point, 2, 3, 1)


def crosscheck(total, independent):
    def load(path, expected):
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == expected, "unrecognized replay")
        systems = json.loads(raw)["systems"]
        require(systems.keys() == ROSTERS.keys(), "incomplete panel")
        return systems

    observed = load(total, "6d3364b5dec8d1eb2b5a9ae0b1dc97169092739096058b8042f959eb714ccc06")
    control = load(independent, "7a10ee6bfc1e8969acd693175ffb70bc820ea6a2180b3aaf65590ee417979745")
    for name, sample in observed.items():
        ref = control[name]
        axes, score = sample["axes"], sample["score"]
        require(sample["complete"] and sample["rows"] == ref["rows"] == ROSTERS[name][0], "incomplete")
        require(len(axes) == ref["coordinates"] and sample["zero_changes"] == ref["zero_changes"], "counts")
        require(sum(a["visits"] > 0 for a in axes) == ref["touched"], "destinations")
        check_component(score, ref["energy"], ref["score_change"], ref["energy_error"])
        for operands in zip(axes, ref["field"], ref["changes"], ref["errors"], strict=True):
            check_component(*operands)
        peak = max(range(len(axes)), key=lambda i: F(axes[i]["error"][1]))
        require(peak == ref["max_flat_index"], "peak")
        print(name, len(axes), ref["touched"], sample["repeated"], sample["zero_changes"], peak,
              *(format(float(v), ".10g") for v in (
                  F(score["error"][1]), F(score["budget"]), F(axes[peak]["error"][1]),
                  F(axes[peak]["budget"]), max(F(a["error"][1])/F(a["budget"])
                    for a in axes if a["visits"]))))
