"""Independent finite-weight examples for the nonrotatable explicit-H loop."""
from fractions import Fraction
import math

from scripts.proof_audit import MUTATIONS, ROOT


def first_peak(candidates):
    # Evaluate a single maximum over complete indexed records, including
    # the seed. Its position wins ties even when the site number is larger.
    seed = (0., None, (0.,) * 9)
    return max([seed, *candidates], key=lambda item: Fraction(item[0]))


def test_equal_weight_retains_the_first_complete_payload():
    earlier = (0.5, 19, tuple(range(9)))
    later = (0.5, 3, tuple(range(10, 19)))
    smaller = (math.nextafter(0.5, 0.), 7, tuple(range(20, 29)))
    assert first_peak([smaller, earlier, later, smaller]) == earlier
    assert first_peak([later, earlier]) == later
    assert first_peak([earlier, (0.5, 19, later[2])]) == earlier


def test_zero_seed_and_smallest_positive_weight():
    zeros = [(-0., 5, (1.,) * 9), (0., 2, (2.,) * 9)]
    tiny = (math.nextafter(0., 1.), 17, (3.,) * 9)
    best = first_peak(zeros)
    assert best[0].hex() == "0x0.0p+0" and best[1:] == (None, (0.,) * 9)
    assert first_peak(zeros + [tiny, tiny]) == tiny


def test_comparing_the_tail_to_the_seed_instead_of_the_current_maximum_loses_it():
    peak = (0.5, 19, tuple(range(9)))
    smaller = (0.25, 7, tuple(range(10, 19)))
    assert first_peak([peak, smaller]) == peak
    assert 0. < smaller[0] < peak[0]
    assert first_peak([peak, smaller])[2] != (0.,) * 9


def test_registered_fold_uses_the_comparison_receipts():
    root = ROOT / "roundoff/src"
    assert "pub mod DirectionFold" in (root / "Lib.antt").read_text().splitlines()
    text = (root / "DirectionFold.antt").read_text()
    for required in ("N.prefer_direction", "IsFinite", "pub fold :", "pub explicit :",
                     "pub First :", "pub Upper :", "pub all_zero :", "pub Replies :"):
        assert required in text
    controls = [t for m, t, before, _ in MUTATIONS if m == "roundoff" and before in text]
    assert sorted(controls) == [
        "first_tie", "fold", "fold", "prefer", "signed_zeros", "smallest_positive"]
