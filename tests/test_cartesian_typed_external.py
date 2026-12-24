"""Guard the public join between source rows, physical site marks, and evaluated pairs."""
from collections import Counter
from fractions import Fraction as Q

from scripts.proof_audit import MUTATIONS, ROOT


def test_original_frame_and_typed_returns_are_joint_conclusions():
    root = ROOT / "roundoff/src"
    title = (root / "CartesianOuter.antt").read_text().split("pub external :", 1)[1].split("\nexternal ", 1)[0]
    for clause in ("D.Calls c atoms ids logs", "D.Checked c atoms ids logs",
                   "D.observed fs ≡ D.expected atoms (R.reference c.model ls rs)",
                   "L.Cover", "S.Linked", "J.Layout", "K.energies", "E.State"):
        assert clause in title
    assert "pub mod CartesianTypedExternal" in (root / "Lib.antt").read_text().splitlines()


def test_implementation_obligations_and_controls_have_unique_sites():
    text = (ROOT / "roundoff/src/CartesianTypedExternal.antt").read_text()
    for clause in ("C.Contract", "C.receptor_pair", "C.exchange", "N.search_gradient",
                   "N.contact_surface", "N.displacement2", "N.accumulate", "T.Run",
                   "T.visited", "B.actual_frames", "B.entries"):
        assert clause in text
    cases = [(name, before, after) for group, name, before, after in MUTATIONS
             if group == "roundoff" and before in text]
    assert Counter(name for name, _, _ in cases) == {
        "eligible": 2, "external_batch": 3, "external_rows": 1}
    for name, before, after in cases:
        assert f"pub {name} :" in text and text.count(before) == 1 and before != after


def test_ordered_receptor_and_unused_site_witness():
    # A nitrogen donor sees a saturated acceptor at 2 A, an inert site,
    # another acceptor at 3 A, then a miss exactly at the open endpoint.
    donor, acceptor = 4, 8
    ligand = [0, donor]
    receptor = [acceptor, 0, acceptor, acceptor]
    active = [(1, j) for j, d in enumerate((2, -2, 3, 8)) if d*d < 64]
    bonds = [bool(ligand[i] & donor and receptor[j] & acceptor) for i, j in active]
    assert active == [(1, 0), (1, 1), (1, 2)]
    assert bonds == [True, False, True]
    assert receptor[active[0][0]] == 0
    # Independent exact scalar fold, with no other nonzero pair weights.
    summed = Q(1.8) + Q(1.7)
    assert summed == Q(7, 2) and summed != 2 * Q(1.8)
    states = [Q(0)]
    for distance, bond in zip((2, 2, 3), bonds, strict=True):
        response = min(1, max(0, (distance - summed) / Q(-.7)))
        states.append(states[-1] - response * bond)
    assert states[1:3] == [-1, -1]
    assert states[2] != states[0]  # The inert second step cannot restart from zero.
    assert [k for k, b in zip(active, bonds) if b] == [(1, 0), (1, 2)]
