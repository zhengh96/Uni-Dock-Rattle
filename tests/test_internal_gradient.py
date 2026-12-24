"""Intramolecular contacts are scaled before the energy cap and projection."""
from pathlib import Path
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_scaled_gradient_handoffs():
    source = (ROOT / "physics/src/lib.rt").read_text()

    def clauses(fn):
        before, after = source.split("pub fn " + fn + "(")
        assert before.rstrip().endswith("#[total]")
        return re.findall(r"ensures \w+ \{ ([^{}]+) \}", after.split("\n{", 1)[0])

    contract = clauses("internal_gradient")
    assert len(contract) == 32
    assert contract[:23] == [
        re.sub(r"\bt\b", "specs.zero", clause.replace("direction", "specs.unit").replace("result.", "result.0."))
        for clause in clauses("pair_contacts")
    ]
    assert contract[23:] == [
        "specs.same result.1.0 (specs.intra_product intra result.0.2.4)",
        "specs.same result.1.1 (specs.intra_product intra result.0.2.5)",
        "specs.same result.2.0 (specs.energy result.1.0)",
        "specs.same result.2.1 (specs.partial result.1.0 result.1.1)",
        "specs.same result.2.2 (specs.partial result.1.0 specs.zero)",
        "specs.same result.3.0 (specs.radial_factor r result.2.1)",
        *(f"specs.same result.3.{i} (specs.radial_axis r result.3.0 d{axis})"
          for i, axis in enumerate("xyz", 1)),
    ]
    search = (ROOT / "physics/src/objective.rs").read_text().split("in &lig.pairs {", 1)[1]
    loop = " ".join(search.split("self.bias", 1)[0].split())
    assert "let a = &lig.sites[i]; let b = &lig.sites[j];" in loop
    assert "crate::contact_surface(d2, a.radius, b.radius)" in loop
    assert "a.contact_flags(b)" in loop
    assert "crate::internal_step(" in loop
    assert "w.hbond, hydro, aromatic, bond, w.intra, r, x[i][0]" in loop
    step = (ROOT / "physics/src/lib.rt").read_text().split("pub fn internal_step(", 1)[1]
    assert "let pair = internal_gradient(d, a, b, w, h, k, hydro, aromatic, bond, intra, r, vx, vy, vz);" in step
    assert "let score = prior + pair.2.0;" in step
    assert not any(text in loop for text in ("active(", "curl(", "charge_product("))
    assert "crate::internal_gradient(" in (ROOT / "numeric/src/driver.rs").read_text()


def test_scaling_precedes_the_cap_and_projection():
    from bench.check_internal_gradient import check_tail
    # Scaling E and S by one half before applying the cap gives 5 and 1.
    # Moving it past the cap gives 10/3 and 4/9 instead.
    good = list(map(word, (10., 4., 5., 1., 0., .5, .5, -1., 0.)))
    args = (20., 8., .5, 2., (1., -2., 0.))
    check_tail(*args, good)
    for i in range(9):
        for mask in (1, 1 << 63):
            wrong = good.copy()
            wrong[i] ^= mask
            with pytest.raises(ValueError):
                check_tail(*args, wrong)
    with pytest.raises(ValueError):
        check_tail(*args, list(map(word, (10., 4., 10./3., 4./9., 0., 2./9., 2./9., -4./9., 0.))))


def test_zero_after_contact_and_after_scaling_are_distinct():
    from bench.check_internal_gradient import branch
    tiny = 5e-324
    with_bond = (-tiny, -0., 0., -0., -0., 0., tiny, 1., False, False, True)
    assert branch(with_bond, 1., 0., 0.) == "contact_zero"
    half = (0., .5, 0., 0., 0., 0., 0., 1., False, False, False)
    assert branch(half, tiny, .5, 0.) == "scaling_zero"
    assert branch(half, tiny, .5, tiny) is None
    assert branch(half, -1., .5, .125) == "other"
