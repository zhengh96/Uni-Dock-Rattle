"""Only a complete Cartesian call in the reviewed image may serve as a witness."""
import math

import pytest

from bench.check_alignment import word
from bench.check_explicit_gradient import WIDTH, staged
from bench.tangent_trace import check


def trace():
    # lengths 1 and 5 with an interior, non-collinear cosine
    row = (1., 0., 0., 0., 0., 0., -3., 0., 4.)
    _, result = staged(row)
    return [
        ("526f0", [*row, 1., 5., 1., 0., 0., -3. * .2, 0., .8, -3. * .2, WIDTH]),
        ("52728", [result[0], -1./WIDTH, -1./(WIDTH*5.)]),
        ("527b5", list(result[1:])),
    ]


def render(records, caller="50007"):
    return "".join(f"reach {pc} {caller} " + " ".join(f"{word(x):016x}" for x in xs)
                   + "\n" for pc, xs in records)


def test_cartesian_call_sites_only():
    for caller in ("50007", "501b3"):
        assert check(render(trace(), caller))["caller"] == caller
    for caller in ("1c6f7", "5fb37", "5fba8", "50002"):
        with pytest.raises(ValueError):
            check(render(trace(), caller))


def test_no_missing_or_spliced_parts():
    parts = trace()
    for bad in (parts[1:], parts[:2], parts[::-1], parts + [parts[-1]]):
        with pytest.raises(ValueError):
            check(render(bad))
    with pytest.raises(ValueError):
        check(render(parts).replace("52728 50007", "52728 501b3"))


def test_each_computed_word_and_signed_zero():
    for n, first in enumerate((9, 0, 0)):
        for i in range(first, len(trace()[n][1])):
            parts = trace()
            values = parts[n][1]
            values[i] = math.nextafter(values[i], math.inf)
            with pytest.raises(ValueError):
                check(render(parts))
    for n, i, value in [(2, 0, +0.), (0, 1, math.inf), (0, 6, -10.)]:
        parts = trace()
        parts[n][1][i] = value
        with pytest.raises(ValueError):
            check(render(parts))
