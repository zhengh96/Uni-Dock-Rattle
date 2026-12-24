"""Independent schedule examples and an explicit source drift alarm for UDR-TAIL01."""

import math
from pathlib import Path

from scripts.proof_audit import MUTATIONS

ROOT = Path(__file__).resolve().parents[1]


def fold(initial, terms):
    for term in terms:
        initial += term
    return initial


def test_grouping_and_branch_counterexamples():
    # Empty Off bias still makes an outer addition. Negative zero weight disables
    # strain even if the ledger has no active penalties.
    assert (-0.0 + 0.0).hex() != (-0.0).hex()
    weight, current, stale = -0.0, 1.0, 0.0
    assert (stale if weight != 0.0 else current) != stale
    assert (-0.0 + 2.0 * 0.0).hex() != (-0.0).hex()
    huge = float(2**53)
    # Folding the anchors into the existing total loses the unit increment.
    assert huge + fold(0.0, [1.0, -huge]) == 1.0
    assert fold(huge, [1.0, -huge]) == 0.0
    # A previously completed bias of huge followed by two ordered rings.
    assert fold(huge, [-huge, 1.0]) == 1.0
    assert fold(huge, [1.0, -huge]) == 0.0
    # The weight multiplies the completed subtotal, even for finite inputs.
    eps = math.ulp(1.0)
    weight = 1.0 + eps
    terms = [1.0, -1.0 + eps]
    assert weight * fold(0.0, terms) == math.nextafter(eps, math.inf)
    assert fold(0.0, [weight * x for x in terms]) == eps


def test_tail_counterexamples():
    bias, ring = 1.0, -1.0
    gaussian = fold(0.0, [bias])
    alignment = fold(0.0, [bias, ring])
    assert gaussian == 1.0 and alignment == 0.0
    assert alignment + 2.0 * 1.0 != alignment + 1.0
    # Prefix value 1, target 0, budget 1. Clearing the prior budget after
    # Off and disabling strain would claim exact agreement with target 0.
    assert abs(fold(1.0, [0.0]) - 0.0) == 1.0


def test_host_tail_order():
    source = (ROOT / "physics/src/objective.rs").read_text()
    assert "if let Self::Off = self { return 0.0; }" in source
    assert "if norm < 1e-6 { return 0.0; }" in source
    anchor = source.split("impl Bias {", 1)[1].split("\n}", 1)[0]
    assert anchor.count("let mut energy = 0.0;") == 1
    assert anchor.count("for row in rows {") == 1
    assert anchor.count("energy = accumulate(energy, e);") == 1
    assert source.count("self.bias.accumulate(") == 1
    tail = """energy = accumulate(energy, self.bias.accumulate(self.anchors, lig, x, g));
        if let Bias::Alignment(k) = self.bias {
            for ring in self.rings {
                energy = accumulate(energy, ring.add_gradient(x, g, self.ring_weights, k));
            }
        }
        if w.torsion_strain != 0.0 {
            let subtotal = strain(&lig.penalties, x, Some(g), w.torsion_strain);
            energy = crate::strain_finish(energy, w.torsion_strain, subtotal).1;
        }
        energy
    }
"""
    assert " ".join(tail.split()) in " ".join(source.split())


def test_proof_and_controls_registered():
    root = ROOT / "roundoff/src"
    assert "pub mod CartesianTail" in (root / "Lib.antt").read_text().splitlines()
    source = (root / "CartesianTail.antt").read_text()
    targets = [name.split(".")[-1] for module, name, _, _ in MUTATIONS
               if module == "roundoff" and name.startswith("DockRoundoff.CartesianTail.")]
    for name in {"order", "off_zero", "gaussian", "alignment", "disabled", "enabled", "tail"}:
        assert "pub " + name + " :" in source
        assert name in targets
