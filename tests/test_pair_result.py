"""Guard the boundary between native Rattle ensures and the AnTT tuple theorem."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_returned_pair_uses_all_native_clauses_in_order():
    source = (ROOT / "gaussian/src/lib.rt").read_text()
    clauses = re.findall(r"ensures\s+\w+\s*\{([^{}]+)\}", source)
    assert len(clauses) == 8
    expected = " × ".join(c.strip().replace("specs.", "") for c in clauses)
    root = (ROOT / "roundoff/src/Lib.antt").read_text()
    assert "pub mod PairResult" in root
    proof = (ROOT / "roundoff/src/PairResult.antt").read_text()
    contract = proof.split("Contract d a b result =", 1)[1].split("\n\n", 1)[0]
    assert " ".join(contract.split()) == expected
    assert "use Rattle.core.specs.Numbers.Elementary as Elementary" in proof
