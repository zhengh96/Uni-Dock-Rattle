"""Guard the ordering and live inputs of the optional inner-box transition."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_centroid_binds_mean_wall_score_and_three_shares_to_one_reciprocal():
    source = (ROOT / "physics/src/lib.rt").read_text()
    header = source.split("pub fn centroid_step(")[1].split("\n{", 1)[0]
    parts = re.findall(r"ensures (\w+) \{ ([^{}]+) \}", header)
    expected = [("inverse", "specs.same result.0 (specs.quotient specs.unit count)")]
    for i, axis in enumerate("xyz"):
        expected.append(("mean_" + axis, f"specs.same result.1.{i} (specs.product result.0 s{axis})"))
    expected.append(("wall", "specs.same result.2.0 (specs.wall_total result.1.0 result.1.1 result.1.2 lx ly lz hx hy hz slope)"))
    for i, axis in enumerate("xyz"):
        expected.append(("wall_" + axis,
                         f"specs.same result.2.{i+1} (specs.wall_derivative result.1.{i} l{axis} h{axis} slope)"))
    expected.append(("score", "specs.same result.3 (specs.accumulate prior result.2.0)"))
    for i, axis in enumerate("xyz"):
        expected.append(("share_" + axis, f"specs.same result.4.{i} (specs.product result.0 result.2.{i+1})"))
    assert parts == expected


def test_centroid_uses_heavy_indices_in_both_passes_and_runs_before_internal():
    source = (ROOT / "physics/src/objective.rs").read_text()
    loop = " ".join(source.split("pub fn cartesian_observed", 1)[1].split("in &lig.pairs", 1)[0].split())
    assert "if a.kind == 0 { continue; } sum = add_components(sum, x[i]); n += 1;" in loop
    assert "if let Some(inner) = self.inner { if n > 0 {" in loop
    assert ("let (_, _, _, score, share) = crate::centroid_step( n as f64, sum[0], sum[1], sum[2], "
            "inner.low[0], inner.low[1], inner.low[2], inner.high[0], inner.high[1], inner.high[2], "
            "10.0, energy); energy = score;") in loop
    assert "if a.kind != 0 { g[i] = add_components(g[i], [share.0, share.1, share.2]); }" in loop
    assert "inner.wall(" not in loop
