"""Guard the public denominator and local evidence links during integration."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STAGES = ("scope", "receptor", "internal", "cutoff", "base", "direction", "charge",
          "inter-cap", "intra-cap", "wall", "anchor", "ring", "strain", "energy",
          "writeback", "cartesian", "projection", "bfgs", "search", "cluster",
          "rescore", "output")


def test_each_algorithm_obligation_has_distinct_evidence_columns():
    path = ROOT / "docs/cartesian-objective.md"
    table = path.read_text().split("## Evidence matrix", 1)[1]
    lines = [x for x in table.splitlines() if x.startswith("|")]
    assert [x.strip() for x in lines[0].split("|")[1:-1]] == [
        "Property", "Scientific specification", "Mathematical proof", "Native contract",
        "Composition", "Execution", "Unresolved obligation"]
    rows = [[x.strip() for x in line.split("|")[1:-1]] for line in lines[2:]]
    assert tuple(row[0] for row in rows) == STAGES
    for row in rows:
        assert len(row) == 7 and all(row)
    for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", path.read_text()):
        assert (path.parent / link).is_file(), link
    for file in ("CONTRIBUTING.md", "AGENTS.md", ".github/pull_request_template.md"):
        assert "cartesian-objective.md" in (ROOT / file).read_text()
