"""Independent slot and routing controls for a single selected hydrogen."""
from fractions import Fraction as Q
from pathlib import Path


END = Q(1, 2**11) + Q(1, 2**26)
MID = Q(1, 2**10) + Q(1, 2**24)


def test_every_axis_and_site_is_distinguishable_in_an_open_contact():
    # D and A share H at zero. Differentiate the scalar -n/(width*sqrt(s))
    # where n = D·A and s = (D·D)(A·A), with respect to each atom.
    d = tuple(Q(i, 4) for i in (1, 2, 2))
    a = tuple(Q(i, 4) for i in (-2, 3, -6))
    width = Q.from_float(0.76604444)
    n, l, r = sum(x*y for x, y in zip(d, a, strict=True)), sum(x*x for x in d), sum(y*y for y in a)
    s, root = l*r, Q(21, 16)
    assert root**2 == s and -width < n/root < 0
    assert l+r-2*n < Q(7, 2)**2
    slots = []
    for left, right in ((1, 0), (-1, -1), (0, 1)):
        for x, y in zip(d, a, strict=True):
            dn = left*y + right*x
            ds = 2*(r*left*x + l*right*y)
            angular = (n*ds - 2*s*dn)/(2*s*root*width)
            slots.append(angular)
            # A squared D-A term isolates radial routing without a square root.
            radial = 2*(x-y)*(left-right)
            assert (radial == 0) == (left == right)
            assert abs(Q(float(angular))-angular) < END
    assert all(abs(v-w) > 2*MID for i, v in enumerate(slots) for w in slots[:i])
    assert all(slots[i] + slots[3+i] + slots[6+i] == 0 for i in range(3))


def test_column_hypotheses_allow_the_exact_budgets_and_size_limit():
    def within(words, targets, limits):
        return all(abs(Q(float(w))-t) <= limit for w, t, limit in zip(words, targets, limits, strict=True))

    # Zero words with each reference displaced by exactly its budget.
    limits = (END, MID, END)
    zero = (0, 0, 0)
    assert within(zero, limits, limits)
    assert not within(zero, limits, (Q(1, 2**11), MID, END))
    assert not within(zero, limits, (END, END, END))
    sizes = (2**23, 2**24, 2**23)
    edge = (0, 2**24, 0)
    assert within(edge, zero, sizes) and not within(edge, zero, (2**23,)*3)
    columns = (zero, zero, (0, 2**25, 0))
    assert all(within(c, c, limits) for c in columns)
    assert all(within(columns[i], zero, sizes) for i in (0, 1, 1))
    assert not within(columns[2], zero, sizes)


MUTATIONS = (
    ("radial_inputs", "radial donor = true", "radial donor = false"),
    ("radial_inputs", "radial hydrogen = false", "radial hydrogen = true"),
    ("radial_inputs", "radial acceptor = true", "radial acceptor = false"),
    ("select", "word donor i g = G.pick i g.2.0 g.2.1 g.2.2", "word donor i g = G.pick i g.4.0 g.4.1 g.4.2"),
    ("select", "word hydrogen i g = G.pick i g.3.0 g.3.1 g.3.2", "word hydrogen i g = G.pick i g.3.1 g.3.0 g.3.2"),
    ("select", "ideal acceptor i ref = component i ref.2", "ideal acceptor i ref = component i ref.1"),
    ("select", "component G.third v = v.2", "component G.third v = v.1"),
    ("select", "budget donor = rat (bit 11) + rat (bit 26)", "budget donor = rat (bit 11)"),
    ("select", "budget hydrogen = rat (bit 10) + rat (bit 24)", "budget hydrogen = rat (bit 11) + rat (bit 26)"),
    ("select", "C.Finite g.2.2 g.3.2 g.4.2", "C.Finite g.2.1 g.3.1 g.4.1"),
    ("select", "Bounded (word role i g) (nat 16777216)", "Bounded (word role i g) (nat 8388608)"),
)


def test_single_slot_takes_only_the_three_column_certificates():
    text = (Path(__file__).resolve().parents[1]/"roundoff/src/RaySlot.antt").read_text()
    sig = text.split("pub select :", 1)[1].split("\nselect ", 1)[0]
    assert " ".join(sig.split()) == (
        "(role : Role) (i : G.Coordinate) (g : N.explicit_tangent_result) (ref : E.Rows) "
        "→ RayDerivative.Bounds g ref → FiniteRows g → Bounded (word role i g) (nat 16777216) × "
        "(abs (real (word role i g) - ideal role i ref) ≤ budget role)")
    for j in range(3):
        assert f"C.Finite g.2.{j} g.3.{j} g.4.{j}" in text
    for j, role in enumerate(("donor", "hydrogen", "acceptor")):
        m = j+2
        assert f"word {role} i g = G.pick i g.{m}.0 g.{m}.1 g.{m}.2" in text
        assert f"ideal {role} i ref = component i ref.{j}" in text
        a, b = (10, 24) if role == "hydrogen" else (11, 26)
        assert f"budget {role} = rat (bit {a}) + rat (bit {b})" in text
    for name, before, after in MUTATIONS:
        assert name in ("select", "radial_inputs") and text.count(before) == 1 and before != after
