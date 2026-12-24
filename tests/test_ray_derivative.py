"""Exact differential of a scalar ramp, independent of the normalized rays."""
from fractions import Fraction as Q
from math import isqrt
from pathlib import Path


WIDTH = Q.from_float(0.76604444)
U, V = (1, 2, 2), (-2, 3, -6)
END = Q(1, 2**11) + Q(1, 2**26)
MID = Q(1, 2**10) + Q(1, 2**24)


def dot(u, v):
    return sum(x*y for x, y in zip(u, v, strict=True))


def derivative(atom, axis):
    # Differentiate -n / (WIDTH * sqrt(s)) along one atom's unit motion.
    dl, dr = ((1, 0), (-1, -1), (0, 1))[atom]
    l, r, n = dot(U, U), dot(V, V), dot(U, V)
    s = l*r
    root = isqrt(s)
    assert root**2 == s and -WIDTH < Q(n, root) < 0
    dn = dl*V[axis] + dr*U[axis]
    ds = 2*(dl*U[axis]*r + dr*V[axis]*l)
    return Q(n*ds - 2*s*dn, 2*s*root) / WIDTH


def projected(i, j, u=U, v=V):
    left, right = [i*x for x in u], [j*y for y in v]
    t = dot(left, right)
    d = tuple(-i*(y-t*x)/WIDTH for x, y in zip(left, right, strict=True))
    a = tuple(-j*(x-t*y)/WIDTH for x, y in zip(left, right, strict=True))
    return d, tuple(-x-y for x, y in zip(d, a, strict=True)), a


def test_nine_slots_match_a_scalar_differential_and_distinguish_permutations():
    rows = tuple(tuple(derivative(k, i) for i in range(3)) for k in range(3))
    assert rows == projected(Q(1, 3), Q(1, 7))
    assert all(sum(column) == 0 for column in zip(*rows, strict=True))
    slots = [x for row in rows for x in row]
    assert min(abs(x) for x in slots) > 2*MID
    assert min(abs(x-y) for i, x in enumerate(slots) for y in slots[:i]) > 2*MID
    assert END < MID
    for x in slots:
        assert abs(Q(float(x))-x) < END


def test_wrong_inverse_length_or_permuted_offset_changes_the_reference():
    for wrong in (projected(Q(1, 3), Q(1, 3)),
                  projected(Q(1, 3), Q(1, 7), v=(3, -2, -6))):
        assert abs(wrong[0][0] - Q(float(derivative(0, 0)))) > END
    # A repeated y premise does not constrain z. Zero at H-z violates the bound.
    assert abs(derivative(1, 2)) > MID


MUTATIONS = (
    ("same_rows", "E.rows (rat D.gain)", "E.rows (neg (rat D.gain))"),
    ("same_rows", "E.rows (rat D.gain) (inv_sqrt l) (inv_sqrt r)",
     "E.rows (rat D.gain) (inv_sqrt l) (inv_sqrt l)"),
    ("same_rows", "(rat a, rat b, rat c) (rat x, rat y, rat z)",
     "(rat a, rat b, rat c) (rat y, rat x, rat z)"),
    ("from_rows", "Column out.2.0 out.3.0 out.4.0", "Column out.4.0 out.3.0 out.2.0"),
    ("from_rows", "ref.0.1 ref.1.1 ref.2.1", "ref.0.1 ref.1.0 ref.2.1"),
    ("from_rows", "ref.0.2 ref.1.2 ref.2.2", "ref.0.2 (neg ref.1.2) ref.2.2"),
    ("from_rows", "R.Rows l r t (axis l c) (axis r z) out.2.2 out.3.2 out.4.2",
     "R.Rows l r t (axis l b) (axis r y) out.2.1 out.3.1 out.4.1"),
)


def test_reference_and_bounds_use_all_native_components_in_order():
    source = Path(__file__).resolve().parents[1] / "roundoff/src/RayDerivative.antt"
    text = source.read_text()
    signature = " ".join(text.split("pub from_rows :", 1)[1].split("\nfrom_rows ", 1)[0].split())
    assert signature.startswith("(l r a b c x y z : ℚ) (out : N.explicit_tangent_result)")
    assert signature.count("→") == 4
    assert "let t = dot (axis l a, axis l b, axis l c) (axis r x, axis r y, axis r z)" in signature
    assert signature.endswith("Bounds out (reference l r a b c x y z)")
    for i, (left, right) in enumerate(zip("abc", "xyz", strict=True)):
        slots = f"out.2.{i} out.3.{i} out.4.{i}"
        assert f"R.Rows l r t (axis l {left}) (axis r {right}) {slots}" in signature
        assert f"Column {slots} ref.0.{i} ref.1.{i} ref.2.{i}" in text
    for slot, target, budget in (("d", "D", (11, 26)), ("h", "H", (10, 24)), ("a", "A", (11, 26))):
        m, n = budget
        assert f"abs (rat (val {slot}) - {target}) ≤ rat (bit {m}) + rat (bit {n})" in text
    for name, before, after in MUTATIONS:
        assert name in ("same_rows", "from_rows") and text.count(before) == 1 and before != after
