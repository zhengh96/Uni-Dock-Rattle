"""One-site charge overrides have equal interaction energy but distinct total energy."""
import json
from pathlib import Path

import pytest

from bench import ff_sources

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("alteration", ["swap", "common_shift", "wrong_total"])
def test_routing_cannot_pass_with_altered_printed_scores(tyk2, tmp_path, monkeypatch, alteration):
    # Isolate the acceptance logic from the six CLI calls in the integration job.
    cases = json.loads((ROOT / "evidence/ff-source-reference.json").read_text())["cases"]
    a, b = "single-ligand_dms", "single-protein_dms"
    if alteration == "swap":
        assert cases[a]["ff_interaction_energy"] == cases[b]["ff_interaction_energy"]
        cases[a], cases[b] = cases[b], cases[a]
    elif alteration == "common_shift":
        for values in cases.values():
            values["vina_pose_score"] += .001
    else:
        cases[a]["ff_total_energy"] += .001

    def score(exe, path, receptor, override, work):
        return cases[work.name]

    monkeypatch.setattr(ff_sources, "score", score)
    with pytest.raises(ValueError, match="reference"):
        ff_sources.run(Path(__file__), tyk2, tmp_path / "trial")
