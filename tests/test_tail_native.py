"""Open analytic examples. No external binary is needed for the reader tests."""
import math

import pytest

from bench import tail_native as t


def synthetic():
    rows = list(t.centers().values())
    for name, indices in t.MOTIONS:
        energy, *coords = t.centers()[name]
        slope = sum(coords[i] for i in indices)
        rows.extend([[energy + sign*t.STEP*slope, *coords] for sign in (-1, 1)])
    return rows


def encode(rows):
    return b"".join((" ".join(str(t.bits(x)) for x in row)+"\n").encode() for row in rows)


def test_centers_and_independent_directions():
    centers = t.centers()
    assert len(centers) == 10 and len(t.requests().splitlines()) == 24
    assert centers["anchor"] == centers["zero"]
    assert centers["anchor"][0] == centers["tiny"][0]
    assert centers["anchor"][1:] != centers["tiny"][1:]
    assert centers["small_first"][0] - centers["large_first"][0] == 2**-50
    assert centers["small_first"][1:] == centers["large_first"][1:]
    assert centers["plus"][0] == centers["minus"][0] == math.nextafter(.5, 0.)
    assert centers["plus"][1:] != centers["minus"][1:]
    slopes = [sum(centers[name][1+i] for i in indices) for name, indices in t.MOTIONS]
    assert slopes == [-15., 5., -22.5, -3., -.5, -2., -.5]
    assert t.check(encode(synthetic())) < 2**-25


@pytest.mark.parametrize("fault", ["swap", "sign", "unit", "reverse", "short", "nan", "extra"])
def test_reader_rejects_counterexamples(fault):
    rows = synthetic()
    if fault == "swap":
        rows[5], rows[6] = rows[6], rows[5]
    elif fault == "sign":
        rows[0][1] = -0.
    elif fault == "unit":
        rows[8][3] = math.nextafter(rows[8][3], 0.)
    elif fault == "reverse":
        rows[-2], rows[-1] = rows[-1], rows[-2]
    elif fault == "short":
        rows.pop()
    elif fault == "nan":
        rows[-1][1] = math.nan
    else:
        rows[-1].append(0.)
    with pytest.raises(ValueError):
        t.check(encode(rows))


def test_reject_wrong_image_before_execution(tmp_path):
    image = tmp_path / "observed"
    image.mkdir()
    (image / "enum_probe").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="digest"):
        t.authenticate(tmp_path)
