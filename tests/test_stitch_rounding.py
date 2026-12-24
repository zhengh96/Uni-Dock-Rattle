"""Independent exact-dyadic checks for the two synthetic Cartesian jobs."""
from fractions import Fraction
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def fold(words):
    state = 0.0
    magnitude = loss = Fraction(0)
    observed = []
    for word in words:
        state += float(word)
        observed.append(state.hex())
        span = magnitude + abs(word)
        assert span <= 2**1020
        step = span / 2**53 + Fraction(1, 2**1075)
        loss += step
        magnitude = span + step
    return observed, loss


def test_alignment_ring_and_strain_order_and_missing_cost():
    tiny, cost = Fraction(1, 2**53), Fraction(1, 2**40)
    prefix = [Fraction(0), Fraction(0), Fraction(1)]
    normal, loss = fold([*prefix, tiny, -1])
    swapped, swapped_loss = fold([*prefix, -1, tiny])
    zero, one = (0.0).hex(), (1.0).hex()
    assert normal == [zero, zero, one, one, zero]
    assert swapped == [zero, zero, one, zero, float(tiny).hex()]
    target = sum(prefix) + tiny + cost - 1
    for trace, allowance in ((normal, loss), (swapped, swapped_loss)):
        difference = abs(Fraction(float.fromhex(trace[-1])) - target)
        assert allowance < difference <= allowance + cost


def test_job_order_and_nonpair_error_have_direct_mutations():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    for module, theorem, site, mutation in (
        ("CartesianStitch", "prepend",
         "event x z = (true, x.word, z, x.target, x.cost)",
         "event x z = (true, x.word, z, x.target, 𝟘)"),
        ("CartesianStitchExamples", "swapped_job",
         "O.output reversed_job reversed_log ≡ half_ulp",
         "O.output reversed_job reversed_log ≡ zero"),
        ("CartesianStitchExamples", "missing_cost",
         "small_target = bit 53 + bit 40", "small_target = bit 53"),
    ):
        text = (src / f"{module}.antt").read_text()
        assert text.count(site) == 1
        assert f"pub {theorem} :" in text
        assert ("roundoff", theorem, site, mutation) in MUTATIONS
