"""A derived diagnostic source may observe, never replace, the search."""
from pathlib import Path
import shutil

import pytest

from bench import retention_trace as trace

ROOT = Path(__file__).resolve().parents[1]


def test_only_observations_are_added(tmp_path):
    source = ROOT / "physics/src"
    dest = tmp_path / "diagnostic"
    trace.instrument(source, dest)
    assert set(f.name for f in dest.iterdir()) == {"search.rs", "pipeline.rs"}
    stages = []
    for name in ("search.rs", "pipeline.rs"):
        code = (dest / name).read_text()
        if name == "search.rs":
            observer = (ROOT / "bench/retention_observer.rs").read_text()
            assert code.endswith(observer)
            code = code.removesuffix(observer)
        lines = code.splitlines(keepends=True)
        observed = [line for line in lines if "trace_snapshot(" in line]
        stages.extend(line.split('"')[1] for line in observed if '("' in line)
        assert "".join(line for line in lines if line not in observed) == (source / name).read_text()
    assert stages == ["chain", "cluster", "refine", "pocket", "pool", "window",
                      "rank", "distinct", "write"]
    with pytest.raises(FileExistsError):
        trace.instrument(source, dest)


@pytest.mark.parametrize("filename", ["search.rs", "pipeline.rs"])
def test_other_versions_cannot_use_observation_points(tmp_path, filename):
    source = tmp_path / "source"
    source.mkdir()
    for name in ("search.rs", "pipeline.rs"):
        shutil.copyfile(ROOT / "physics/src" / name, source / name)
    with (source / filename).open("a") as f:
        f.write("// changed\n")
    with pytest.raises(ValueError, match="source"):
        trace.instrument(source, tmp_path / "diagnostic")
    assert not (tmp_path / "diagnostic").exists()
