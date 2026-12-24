"""Two independently plausible prefix outputs can describe distinct poses."""
from pathlib import Path
from fractions import Fraction as Q

from scripts.proof_audit import MUTATIONS


def wall(x):
    return 10 * max(0, abs(x) - 1), 10 if x > 1 else -10 if x < -1 else 0


def test_shared_wall_inputs_and_prior_field():
    # Identical energies permit a spurious sign change if the fields are
    # supplied independently. An attached write must retain the old force.
    assert wall(2)[0] == wall(-2)[0]
    kick = -1
    assert wall(2)[1] + kick == 9
    assert wall(-2)[1] + kick == -11
    assert kick != wall(2)[1] + kick


def test_mean_transfer_does_not_pick_a_gradient_at_a_kink():
    positions = (1., 1. + 2.**-52)
    exact = sum(map(Q, positions)) / 2
    stored = sum(positions) / 2
    assert exact - Q(stored) == Q(1, 2**53)
    assert wall(exact)[0] - wall(stored)[0] == Q(10, 2**53)
    assert (wall(exact)[1] / 2, wall(stored)[1] / 2) == (5, 0)


def test_registered_joint_calls():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    assert "pub mod CartesianProgram" in (src / "Lib.antt").read_text()
    text = (src / "CartesianProgram.antt").read_text()
    for call in ("Suffix.join ", "Join.no_inner ", "Centroid.with_inner "):
        assert text.count(call) == 1
    controls = [(name.split(".")[-1], before, after)
                for module, name, before, after in MUTATIONS
                if module == "roundoff" and name.startswith("DockRoundoff.CartesianProgram.")]
    expected = [
        ("finish", "Sweep.Matches g v → Result prefix s m a e g v", "Sweep.Matches g v → Result prefix s m a 𝟘 g v"),
        ("finish", "Score.Completed prefix s m a e → Sweep.Matches g v", "Score.Completed prefix s m a e → Sweep.Matches (λ axis. W.cleared) v"),
        ("plain", "(H.final t ks trace g) (H.expected t ks trace base_ref)\nplain c", "g (H.expected t ks trace base_ref)\nplain c"),
        ("centered", "(H.final t ks trace spread) (H.expected t ks trace shared_ref)\ncentered c", "(H.final t ks trace g) (H.expected t ks trace shared_ref)\ncentered c"),
        ("centered", "(H.expected t ks trace shared_ref)\ncentered c", "(H.expected t ks trace base_ref)\ncentered c"),
    ]
    assert sorted(controls) == sorted(expected)
    for _, before, _ in controls:
        assert text.count(before) == 1
