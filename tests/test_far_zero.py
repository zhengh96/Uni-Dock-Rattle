"""IEEE controls for the two hydrophobic accumulators at the upper knot."""
import math
from collections import Counter
from pathlib import Path
import struct
import sys

from scripts.proof_audit import MUTATIONS


def word(x):
    return struct.pack(">d", x)


def test_tail_signed_zeros():
    # Compare the two consumed slots and keep the reported component separate.
    edge = math.ulp(0.)
    for h in (-sys.float_info.max, -1., -edge):
        for x in (-sys.float_info.max, -edge, -0., 0., edge, sys.float_info.max):
            assert word(h * 0.) == word(-0.) != word(0.)
            assert word(x + (h + 0.) * 0.) == word(x)
    for h in (-0., 0., edge, 1.):
        assert word(-0. + (h + 0.) * 0.) != word(-0.)


def test_predecessor_violates_both_equalities():
    # A gap one word inside the open ramp, using its exact unit width.
    lo, hi = 0.5, 1.5
    d = math.nextafter(hi, lo)
    assert lo < d < hi
    h = -1.
    energy = h * ((hi - d) / (hi - lo))
    radial = h * (-1. / (hi - lo))
    assert (word(energy), word(radial)) == (word(-2.**-52), word(1.))


def test_far_zero_registration():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    assert "pub mod FarZero" in (root / "Lib.antt").read_text().splitlines()
    targets = Counter(t.rsplit(".", 1)[1] for m, t, _, _ in MUTATIONS
                      if m == "roundoff" and t.startswith("DockRoundoff.FarZero."))
    assert targets == Counter(identity=1, tail=2, omitted=1, witness=1, below=1, nonnegative=1)
