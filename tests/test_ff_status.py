"""Cross-check the optional FF score and bounded optimizer outcome in DOCK3."""
from fractions import Fraction
from io import StringIO
from math import inf, nextafter, sqrt
from types import SimpleNamespace

import pytest
from rdkit import Chem

from ud2.output import forcefield


def read(steps, mode, score, outcome):
    cfg = SimpleNamespace(ff_steps=steps, ff_mode=mode, decomp=False)
    packet = "ff 1 2 3 4 5\n"
    if score:
        packet += "opt -2\n"
    if outcome:
        packet += f"cart {outcome}\n"
    molecule = Chem.MolFromSmiles("C")
    forcefield(molecule, StringIO(packet + "terms\n"), cfg, 1, expected=True)
    return molecule


@pytest.mark.parametrize("steps,mode,score,outcome", [
    (0, 0, False, ""),
    (5, 0, True, ""),
    (5, 1, True, "5 0.55 step limit"),
    (5, 1, True, f"5 {nextafter(0.1, inf)} step limit"),
    (5, 1, True, "0 0.1 gradient converged"),
    (5, 1, True, "5 0 gradient converged"),
    (5, 1, True, "3 0.4 line search stalled"),
    (5, 1, False, "0 0.4 line search stalled"),
    (5, 1, False, "0 0 bond length limit"),
])
def test_valid_field_outcomes(steps, mode, score, outcome):
    m = read(steps, mode, score, outcome)
    assert bool(m.HasProp("opt_ff_vina_affinity_score")) == score
    assert m.HasProp("ff_minimize_status") == mode
    if mode:
        if score:
            keys = list(m.GetPropNames())
            assert keys.index("opt_ff_vina_affinity_score") < keys.index("ff_minimize_steps")
        count, norm, status = outcome.split(maxsplit=2)
        assert m.GetProp("ff_minimize_steps") == count
        assert m.GetProp("ff_minimize_status") == status
        assert float(m.GetProp("ff_minimize_gradient_norm")) == float(f"{float(norm):.9g}")


@pytest.mark.parametrize("steps,mode,score,outcome", [
    (0, 0, True, ""),
    (5, 0, False, ""),
    (5, 1, False, "2 0.05 gradient converged"),
    (5, 1, False, "0 0 gradient converged"),
    (5, 1, True, "0 2 line search stalled"),
    (5, 1, True, "0 0 bond length limit"),
    (5, 1, True, "1 1 bond length limit"),
    (5, 1, True, "5 1 line search stalled"),
    (5, 1, True, "3 1 step limit"),
    (5, 1, True, "6 0 gradient converged"),
    (5, 1, True, "-1 0 gradient converged"),
    (5, 1, True, "1 -0.05 gradient converged"),
    (5, 1, True, "1 2 unknown"),
    (5, 1, True, f"0 {nextafter(0.1, inf)} gradient converged"),
    (5, 1, True, "5 0 step limit"),
    (5, 1, False, "0 0.1 line search stalled"),
])
def test_impossible_field_outcomes(steps, mode, score, outcome):
    with pytest.raises(ValueError):
        read(steps, mode, score, outcome)


def test_cartesian_tolerance_has_disjoint_rounded_norms():
    # The comparison is safe before formatting the norm to nine digits.
    threshold = 0.1 * 0.1
    above = nextafter(threshold, inf)
    midpoint = (Fraction(0.1) + Fraction(nextafter(0.1, inf))) / 2
    assert Fraction(threshold) < midpoint**2 < Fraction(above)
    assert sqrt(threshold) == 0.1 < sqrt(above)
