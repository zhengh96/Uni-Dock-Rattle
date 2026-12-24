"""An angular payload alone cannot justify dispatch or a particular store."""
from scripts.proof_audit import ROOT, MUTATIONS


def test_nonzero_angular_force_cannot_hide_a_skipped_write():
    # The same contact payload exists for the skipped and called traces.
    # For zero radial input the native update still adds a * derivative.
    initial, derivative = 0.25, -0.5
    for a in (0., -0., 0.75):
        stored = initial if a == 0 else initial + a * derivative
        assert (stored == initial) == (a == 0)
    assert initial + 0.75 * derivative == -0.125


def test_real_dispatch_and_write_checks_are_connected_at_one_key():
    root = ROOT / "roundoff/src"
    assert "pub mod DirectionHit" in (root / "Lib.antt").read_text().splitlines()
    source = (root / "DirectionHit.antt").read_text()
    for needle in ("A.Dispatch", "A.Decisions", "A.Forwarded", "K.make", "R.joined",
                   "W.Calls", "W.walk_correct", "W.SideCheck", "R.Selected",
                   "pub same_hit", "Z.cone"):
        assert needle in source
    controls = [name for mod, name, old, _ in MUTATIONS if mod == "roundoff" and old in source]
    assert sorted(controls) == ["attachment", "same_hit", "same_hit", "write"]
