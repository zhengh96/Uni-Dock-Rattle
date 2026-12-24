"""The exact two nested results must satisfy both theorem hypotheses."""
import math
from pathlib import Path
import re

import pytest

from bench.check_numeric import bits

ROOT = Path(__file__).resolve().parents[1]


def clauses(source, name):
    fields = source.split(f"pub fn {name}(", 1)
    assert len(fields) == 2 and fields[0].rstrip().endswith("#[total]")
    contract = fields[1].split("\n{", 1)[0]
    return [c.strip() for c in re.findall(r"ensures\s+\w+\s*\{([^{}]+)\}", contract)]


def test_native_composition_preserves_both_contracts():
    physics = (ROOT / "physics/src/lib.rt").read_text()
    gaussian = (ROOT / "gaussian/src/lib.rt").read_text()
    native = clauses(physics, "pair_base")
    first = [s.replace("result.", "result.0.").replace("specs.", "Gauss.")
             for s in clauses(gaussian, "gaussian_pair")]
    second = [s.replace("result.", "result.1.").replace(" w e)", " w result.0.6)")
              .replace(" w s)", " w result.0.7)") for s in clauses(physics, "add_repulsion")]
    assert len(first) == 8 and len(second) == 3 and native == first + second
    assert "use Rattle.gaussian.specs as Gauss" in physics
    assert "pub use physics::pair_base;" in (ROOT / "numeric/src/main.rt").read_text()
    full = clauses(physics, "pair_contacts")
    assert full[:11] == [c.replace("result.", "result.0.") for c in native]
    assert physics.count("let base = pair_base(d, a, b, w);") == 1
    assert (ROOT / "physics/src/vina.rs").read_text().count("crate::pair_interaction(") == 1
    assert (ROOT / "numeric/src/driver.rs").read_text().count("crate::pair_base(") == 1


def test_total_checker_detects_each_return_channel():
    from bench.check_pair_total import check_row
    row = (-1., -0.5, 0.25, 0.75)
    x = math.exp(-4.)
    p, q = -0.5*x, 0.25*x
    e, slope = p+q, 8*p+2*q
    words = tuple(map(bits, (-4., -4., x, x, p, q, e, slope, .75, e+.75, slope-1.5)))
    check_row(row, words)
    for i in range(len(words)):
        changed = list(words)
        changed[i] ^= 1 << 39
        with pytest.raises(ValueError):
            check_row(row, tuple(changed))
