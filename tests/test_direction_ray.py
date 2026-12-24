"""Coordinate differences, radius and normalization must share one checked result."""
from pathlib import Path

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_direction_ray_called_by_both_geometries_and_diagnostic():
    geometry = (ROOT / "physics/src/geometry.rs").read_text()
    assert "pub fn direction_ray(" in (ROOT / "physics/src/lib.rt").read_text()
    assert "crate::direction_ray(" in geometry
    sample = (ROOT / "physics/src/lib.rt").read_text().split("pub fn explicit_sample(", 1)[1].split("\n}", 1)[0]
    sites = [f"{site}[{i}]" for site in ("donor", "hydrogen", "acceptor") for i in range(3)]
    assert "".join(geometry.split()).count("crate::explicit_sample(" + ",".join(sites) + ")") == 1
    assert sample.count("direction_ray(") == 2
    assert "let l = direction_ray(dx, dy, dz, hx, hy, hz);" in sample
    assert "let r = direction_ray(ax, ay, az, hx, hy, hz);" in sample
    assert geometry.count("ray(antecedent, donor)") == geometry.count("ray(acceptor, donor)") == 1
    assert "scale(1.0 / l," not in geometry and "scale(1.0 / r," not in geometry
    assert 'Some("ray")' in (ROOT / "numeric/src/driver.rs").read_text()
    assert "direction_ray=" in (ROOT / "bench/check_numeric.py").read_text()


@pytest.mark.parametrize("row,expected", [
    ((0., 0., 0., 0., 0., 0.), (0.,)*9),
    ((1., -1., 3., -2., -5., 3.), (3., 4., 0., 25., 5., .2, .6000000000000001, .8, 0.)),
    ((-0., -5e-324, 0., 0., 0., 0.), (-0., -5e-324, 0., 0., 0., 0., 0., 0., 0.)),
    ((2.**-537, 0., 0., 0., 0., 0.), (2.**-537, 0., 0., 5e-324, 2.**-537, 2.**537, 1., 0., 0.)),
])
def test_reject_corruption_of_every_intermediate(row, expected):
    from bench.check_ray import check
    bits = list(map(word, expected))
    check(row, bits)
    for i in range(9):
        wrong = bits.copy()
        wrong[i] ^= 1
        with pytest.raises(ValueError):
            check(row, wrong)
