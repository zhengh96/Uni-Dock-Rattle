"""Distinguish early termination from choosing the wrong directional derivative."""
from fractions import Fraction as Q

from scripts.proof_audit import ROOT, MUTATIONS


def test_a_saturated_incumbent_requires_a_real_upper_bound():
    # The reverse call is skipped at weight one. Without an upper bound
    # a single ulp above one changes the mathematical maximum.
    incumbent = Q(1)
    for delta in (Q(-1, 2**53), 0, Q(1, 2**52)):
        other = incumbent + delta
        eager = max(("ligand", incumbent), ("receptor", other), key=lambda row: row[1])
        assert (eager[0] == "ligand") == (other <= 1)


def test_roles_keep_the_first_payload_and_clear_reverse_attachments():
    root = ROOT / "roundoff/src"
    assert "pub mod DirectionRoles" in (root / "Lib.antt").read_text().splitlines()
    source = (root / "DirectionRoles.antt").read_text()
    for term in ("N.forward_donor", "N.reverse_donor", "N.prefer_direction",
                 "F.prefer", "C.Donates", "A.Choice", "W.called", "W.skipped",
                 "pub first_maximum", "pub forwarded", "F.explicit"):
        assert term in source
    controls = [name for project, name, before, _ in MUTATIONS
                if project == "roundoff" and before in source]
    assert sorted(controls) == ["early", "first_maximum", "first_maximum", "forwarded", "roles", "roles"]
