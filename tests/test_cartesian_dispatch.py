"""Routing is a function of the original roster, independent of contact count."""
from fractions import Fraction
from itertools import product
from pathlib import Path


def run(kinds, xyz, box, *, wrongly_require_contact=False, contacts=()):
    count = sum(kind != 0 for kind in kinds)
    if box is None or count == 0 or (wrongly_require_contact and not contacts):
        return 0, []
    total = sum(x for x, kind in zip(xyz, kinds, strict=True) if kind)
    mean = Fraction(total, count)
    lo, hi = box
    slope = 10 if mean > hi else -10 if mean < lo else 0
    return 10 * max(0, mean - hi, lo - mean), [
        (i, Fraction(slope, count)) for i, kind in enumerate(kinds) if kind]


def test_same_external_journal_different_inner_results():
    # No receptor, no intra pairs, no outer wall or bias. A single active
    # site must still pay its centroid cost, even with zero contacts.
    for mask in product((False, True), repeat=3):
        chosen = [i for i, active in enumerate(mask) if active]
        xyz = [4, -2, 7]
        assert run(mask, xyz, None) == (0, [])
        if not chosen:
            assert run(mask, xyz, (-1, 1)) == (0, [])
            continue
        mean = sum(Fraction(xyz[i], len(chosen)) for i in chosen)
        for low, high in ((-1, 1), (-6, 8), (-4, -3)):
            delta = mean - min(high, max(low, mean))
            rate = Fraction(10 * ((delta > 0) - (delta < 0)), len(chosen))
            expected = (10 * abs(delta), [(i, rate) for i in chosen])
            assert run(mask, xyz, (low, high)) == expected
            assert run(mask, xyz, (low, high), wrongly_require_contact=True) != expected
    # A wall at the represented centroid costs zero but has a nonempty
    # scatter. Energy alone cannot certify the route.
    assert run((1, 7, 0), xyz, (-1, 1)) == (0, [(0, 0), (1, 0)])


def test_dispatch_links_both_branches_to_the_same_setup():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    text = (src / "CartesianDispatch.antt").read_text()
    for callee in ("Gate.route ", "Program.plain ", "Program.centered "):
        assert text.count(callee) == 1
    assert "Gate.dispatch box sites" in text
    assert "Gate.word sites" in text
    assert "J.Counted" not in text
    assert "Gate.capacity sites" in text


def test_both_continuations_bind_the_prepared_list():
    text = (Path(__file__).resolve().parents[1] / "roundoff/src/CartesianDispatch.antt").read_text()
    after = text.split("abbrev After :", 1)[1].split("abbrev pub Selected :", 1)[0]
    assert "(ks : List I.Key)" not in after
    assert "let ks = i.internal in" in after
    assert "H.Calls t i.atoms.ligand ks trace" in after
    assert "Prep.build sites i.neighbors i.exclusions i.torsions ≡ some i.internal" in text
    assert "Prep.Matches i.setup.model sites i.neighbors i.exclusions i.torsions i.internal" in text
    assert text.count("i.factor i.flags i.internal trace") == 2
