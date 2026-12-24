"""Reference contacts distinguish angle dispatch, strength and attachment."""
from fractions import Fraction as Q
import math

from scripts.proof_audit import MUTATIONS, ROOT


def test_strict_dispatch_of_reached_contacts_only():
    # Site 1 is both a donor and an acceptor. A single dual-role site
    # cannot supply both ends of a bond to an inert neighbor.
    ligand = [set(), {"D", "A"}]
    receptor = [{"A"}, set(), {"D"}, {"D", "A"}, {"A"}, {"D"}]
    distances = [2., 2., math.nextafter(3., 0.), 3., math.nextafter(3., 4.), 8.]
    reached = [(1, j) for j, r in enumerate(distances) if Q(r)**2 < 64]
    assert reached == [(1, 0), (1, 1), (1, 2), (1, 3), (1, 4)]
    calls = []
    for i, j in reached:
        roles = {(x, y) for x in ligand[i] for y in receptor[j]}
        cross = bool(roles & {("D", "A"), ("A", "D")})
        if cross and Q(distances[j]) < Q(1.5 + 1.5):
            calls.append((i, j))
    assert calls == [(1, 0), (1, 2)]


def test_rounded_radii_can_turn_an_exact_overlap_into_a_tie():
    a = 1.5
    b = math.nextafter(a, math.inf)
    assert Q(3) < Q(a) + Q(b)
    assert a + b == 3.


def test_fired_gate_allows_both_weight_extremes():
    # A single explicit hydrogen on the axis through D=0 and A=2.
    # The radii sum to 3, so the radial response saturates at one.
    donor, acceptor = Q(0), Q(2)
    radius, radii = acceptor - donor, Q(3)
    gap = radius - radii
    assert radius < radii and not radius < gap
    assert gap <= Q(-0.7)
    terms = []
    for hydrogen in (Q(-1), Q(1)):
        u, v = donor - hydrogen, acceptor - hydrogen
        cosine = u * v / (abs(u) * abs(v))
        weight = min(1, max(0, -cosine / Q(0.76604444)))
        terms.append(-weight)
    assert terms == [0, -1]


def test_binding_log_and_controls_are_registered():
    root = ROOT / "roundoff/src"
    assert "pub mod CartesianAngleGate" in (root / "Lib.antt").read_text().splitlines()
    src = (root / "CartesianAngleGate.antt").read_text()
    for term in ("N.angle_gate ", "lt_iff ", "C.Meaning", "C.Donates", "G.geometry_outputs",
                 "T.strict_decision", "D.external_rows", "D.Checked", "B.Runs", "D.Calls",
                 "N.search_gradient", "K.make", "pub unit_active :", "pub external_rows :"):
        assert term in src
    controls = [(name, before) for project, name, before, _ in MUTATIONS
                if project == "roundoff" and before in src]
    assert sorted(n for n, _ in controls) == [
        "dispatch", "dispatch", "gate_batch", "gate_batch", "selection", "unit_active"]
    assert all(src.count(before) == 1 for _, before in controls)
