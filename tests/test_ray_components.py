"""Retain all three signed displacement residuals from the same normalized ray."""
from fractions import Fraction
import math
from pathlib import Path

from bench import check_ray


def test_directed_residuals_cover_all_axes_with_one_shared_radius():
    text = (Path(__file__).parents[1] / "roundoff/src/RayDomain.antt").read_text()
    assert "pub ray_components :" in text
    for i, (x, y) in enumerate(zip("abc", "uvw", strict=True), 1):
        assert f"abs (val out.2.{i} * val out.1 - (val {x} - val {y})) ≤ bit 37 * val out.1" in text


def test_oriented_residuals_distinguish_equal_norms_and_swapped_fields():
    row = (1., -1., 3., -2., -5., 3.)
    exact = [Fraction(row[i])-Fraction(row[i+3]) for i in range(3)]
    scaled = check_ray.component_errors(5., exact, (.6, .8, 0.))
    assert max(scaled) < Fraction(1, 2**49) and scaled[0] > 0
    for altered in ((-.6, -.8, 0.), (.8, .6, 0.), (.6, 0., .8)):
        assert check_ray.norm2(altered) == check_ray.norm2((.6, .8, 0.))
        assert max(check_ray.component_errors(5., exact, altered)) >= 1


def test_discrepancy_uses_unrounded_coordinate_difference():
    origin = 2.**-80
    radius = 1.e-6
    assert radius - origin == radius
    x = Fraction(radius)-Fraction(origin)
    assert check_ray.component_errors(radius, (x, 0, 0), (1., 0., 0.)) == (
        Fraction(origin), 0, 0)
    assert math.sqrt(radius*radius) == radius
