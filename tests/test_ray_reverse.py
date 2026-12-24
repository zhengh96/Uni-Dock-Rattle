"""The moving site is the acceptor only in the receptor-donor branch."""
from pathlib import Path

import pytest

from bench.check_explicit_gradient import WIDTH, smooth, staged

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_asymmetric_orthogonal_component_distinguishes_reversed_gradients():
    # The donor's x derivative vanishes. The acceptor's does not.
    row = (1., 0., 0., 0., 0., 0., -.75, 0., 1.)
    assert sum((row[i] - row[i+6])**2 for i in range(3)) < 3.5**2
    exact = smooth(row)
    arm, words = staged(row)
    assert arm == "ramp"
    assert words == pytest.approx(exact, rel=0., abs=5.e-16)
    assert words[1] == pytest.approx(0., abs=5.e-16)
    assert words[7] == pytest.approx(-.64 / (1.25 * WIDTH))
    assert words[4] == pytest.approx(-words[7])


def test_reverse_uses_the_receptor_roster_but_ligand_radial_frame():
    assert "pub mod RayReverse" in (SRC / "Lib.antt").read_text().splitlines()
    src = " ".join((SRC / "RayReverse.antt").read_text().split())
    assert "e.model.receptor j" in src
    assert "H.hit L.acceptor" in src
    assert "L.ideal L.acceptor" in src and "L.budget L.acceptor" in src
    header, proof = src.split("pub reverse_samples :", 1)[1].split("reverse_samples e ", 1)
    for need in ("(j ∷ js) ≡ hydrogens k.1", "U.Observed (donor e) (positions e) (acceptor e)",
                 "F.Calls F.seed", "R.compare true", "X.Receipt e old", "F.Maximum",
                 "W.scatter e.axis e.field h.side ≡ e.field", "Selected e"):
        assert need in header
    for assumed in ("S.Valid", "S.Near", "C.Log", "C.Chosen", "F.Finite",
                    "¬ F.Upper", "R.Better", "J.MainCall", "J.Ready"):
        assert assumed not in header
    for need in ("U.scan", "X.joint", "A.gate_batch", "same_hit", "R.receptor"):
        assert need in proof


def test_owned_mutations_cover_the_role_and_live_field():
    from scripts.proof_audit import MUTATIONS
    rows = [(target, old) for _, target, old, _ in MUTATIONS
            if target.startswith("DockRoundoff.RayReverse.")]
    for declaration, site in (("one", "L.ideal L.acceptor"), ("one", "H.hit L.acceptor"),
                              ("reverse_samples", "U.Observed"), ("reverse_samples", "hydrogens k.1"),
                              ("reverse_samples", "R.compare true"), ("reverse_samples", "R.receptor y"),
                              ("reverse_samples", "e.field"), ("prior_bound", "F.score F.seed"),
                              ("prior_bound", "x ≡ F.winner"), ("prior_bound", "U.Observed"),
                              ("prior_bound", "C.ids ps")):
        assert any(target.endswith("." + declaration) and site in old for target, old in rows)


def test_identical_positive_scans_forbid_a_reverse_win():
    donor = (-1., 0., 0.)
    acceptor = (1., 0., 0.)
    forward = staged((*donor, 0., .5, 0., *acceptor))[1]
    reverse = staged((*acceptor, 0., -.5, 0., *donor))[1]
    assert 0. < reverse[0] == forward[0] < 1.
    assert not reverse[0] > forward[0]
    assert reverse[8] == -forward[2] != 0.


def test_strict_replacement_binds_the_forward_incumbent_to_the_same_sites():
    src = " ".join((SRC / "RayReverse.antt").read_text().split())
    prior = src.split("abbrev pub Prior :", 1)[1].split("pub reverse_samples :", 1)[0]
    for term in ("x false = x ≡ F.seed", "hydrogens e.key.0", "F.Calls F.seed",
                 "U.Observed (acceptor e) (J.positions e) (donor e)",
                 "x ≡ F.winner F.seed", "F.Maximum"):
        assert term in prior
    header = src.split("pub reverse_samples :", 1)[1].split("reverse_samples e ", 1)[0]
    assert "Prior e hydrogens x a" in header and "First e hydrogens x a" in header
    assert "IsFinite x" not in header and "F.score F.seed ≤" not in header
