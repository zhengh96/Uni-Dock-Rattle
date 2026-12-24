"""Arithmetic and host controls for the conditional Cartesian tail field theorem."""
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def apply(field, writes):
    result = list(field)
    for target, delta in writes:
        result[target] += delta
    return result


def test_repeated_destination_and_phase_boundaries():
    old = [1.0] * 5
    anchors = [(0, 1.0)]
    ring = [(0, 1.0)]
    strain = [(i, 1.0) for i in range(4)]
    after_anchor = apply(old, anchors)
    after_ring = apply(after_anchor, ring)
    assert after_anchor == [2, 1, 1, 1, 1]
    assert after_ring == [3, 1, 1, 1, 1]
    assert apply(after_ring, strain) == [4, 2, 2, 2, 1]
    assert apply(after_anchor, strain) != apply(after_ring, strain)
    assert apply(old, anchors + [(1, 1.0)] + strain) != apply(after_ring, strain)
    # A swapped phase and an ignored old field are separately observable.
    huge = 2.0**53
    assert apply([huge], [(0, 1.0), (0, -huge)]) == [0]
    assert apply([huge], [(0, -huge), (0, 1.0)]) == [1]
    assert apply([0.0], [(0, 1.0), (0, -huge)]) != [0]


def test_zero_events_need_addresses_even_when_final_words_agree():
    old = [-0.0, 0.0]
    first = [(0, 0.0)]
    wrong = [(1, 0.0)]
    last = [(0, 1.0)]
    assert apply(old, first)[0].hex() != apply(old, wrong)[0].hex()
    assert apply(old, first + last) == apply(old, wrong + last)


def test_asymmetric_ring_and_inherited_budget():
    # Cyclic determinant in the host, independently expanded on each axis.
    tangent = (2, 3, 5)
    chord = (7, 11, 13)
    x, y, z = tangent
    p, q, r = chord
    expected = (y * r - z * q, z * p - x * r, x * q - y * p)
    assert expected == (-16, 9, 1)
    assert y * q - z * r != expected[0]
    # A ring contributing zero cannot repair an inherited error of one.
    # Use rationals to retain the subnormal increment in the bound.
    old, reference = 1, 0
    cost = Fraction(1, 2**50) * abs(old) + Fraction(1, 2**1071)
    difference = abs((old + 0) - (reference + 0))
    assert cost < difference <= 1 + cost


def test_host_routing():
    objective = (ROOT / "physics/src/objective.rs").read_text()
    assert "g[i] = add(g[i], gradient);" in objective
    geometry = (ROOT / "physics/src/geometry.rs").read_text()
    assert "[a[0] + b[0], a[1] + b[1], a[2] + b[2]]" in geometry
    for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        call = (f"crate::ring_write(g[i][{i}], shared[{i}], tangent[{j}], tangent[{k}], "
                f"chord[{j}], chord[{k}]).2")
        assert objective.count(call) == 1
    source = (ROOT / "physics/src/torsion.rs").read_text()
    assert "for j in 0..4 {" in source and "g[a[j]] = [x, y, z];" in source


def test_tail_field_obligations():
    source = (ROOT / "roundoff/src/CartesianTailField.antt").read_text()
    for name in ("ring_axis", "step", "sweep", "compose", "tail", "misrouted", "live", "cyclic"):
        assert f"pub {name} :" in source
