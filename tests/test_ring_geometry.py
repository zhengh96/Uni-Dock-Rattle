"""Independent polygon controls and actual production host via the Rust development export."""
from fractions import Fraction as Q
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_geometry_and_hand_derivative():
    from bench import ring_geometry as ring

    assert ring.PLAN == sha256((ROOT / "docs/ring-geometry-plan.md").read_bytes()).hexdigest()
    cases = ring.panel()
    assert len(cases) == 15
    energy, g = ring.reference(cases["five"])
    # Double area (-7,-7,18), dA/dz at the first vertex (-4,-1,0).
    ratio = Q(324, 422)
    assert energy == -Q(3, 2)*ratio
    assert g[3][2] == ratio/5 + Q(3*324*35, 422**2)
    assert [sum(axis) for axis in zip(*g)] == [ratio/2, ratio, ratio]
    assert g[1] == (0, 0, 0)
    assert ring.reference(cases["stress"]) == (energy, g)


@pytest.mark.parametrize("size", ["five", "six"])
def test_real_symmetries_and_zero_radius(size):
    from bench import ring_geometry as ring

    cases = ring.panel()
    value, field = ring.reference(cases[size])
    assert -Q(3, 2) < value < 0
    for suffix in ("reverse", "rotate", "translate"):
        assert ring.reference(cases[size + "-" + suffix]) == (value, field)
    e, tilt = ring.reference(cases[size + "-center"])
    assert e == value
    assert all(sum(axis) == 0 for axis in zip(*tilt))
    assert any(v != 0 for p in tilt for v in p)
    for i in cases[size].ids:
        assert [v - t for v, t in zip(field[i], tilt[i])] == [
            -value*Q(axis, 3*len(cases[size].ids)) for axis in (1, 2, 2)]


def test_area_guard_on_stored_words():
    from bench import ring_geometry as ring

    cases = ring.panel()
    for name in ("below", "coincident"):
        energy, field = ring.reference(cases[name])
        assert energy == 0 and not any(map(any, field))
    for name in ("equal", "above"):
        energy, field = ring.reference(cases[name])
        assert energy == -Q(3, 2)
        assert field[0] == (Q(1, 10), Q(1, 5), Q(1, 5))


def build(tmp):
    from bench import ring_geometry as ring

    shutil.copytree(ROOT / "physics/src", tmp / "physics/src")
    (tmp / "kernels.rs").write_text(render(ROOT))
    modules, sep, _ = (ROOT / "bench/dev_search.rs").read_text().partition("use std::io::")
    assert sep
    driver = tmp / "main.rt"
    ring.export(driver)
    with pytest.raises(FileExistsError):
        ring.export(driver)
    text = driver.read_text().removeprefix("#![dialect(Rust)]").replace("use physics::", "use crate::")
    assert text.count(".add_gradient(") == 1
    path = tmp / "bench/probe.rs"
    path.parent.mkdir()
    path.write_text(modules + text.replace("fn main() -> u8", "fn entry() -> u8")
                    + "\nfn main() { std::process::exit(i32::from(entry())); }\n")
    binary = tmp / "probe"
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1", path, "-o", binary],
                   cwd=tmp, env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(tmp)), check=True, timeout=90)
    return binary, sha256(binary.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def observed(tmp_path_factory):
    from bench import ring_geometry as ring

    job = tmp_path_factory.mktemp("ring")
    binary, pin = build(job)
    summary = ring.replay(binary, pin, job / "out")
    return binary, pin, summary, (job / "out/stdout").read_bytes()


def test_actual_ring_call_and_program_binding(observed, tmp_path):
    from bench import ring_geometry as ring

    binary, pin, summary, data = observed
    assert summary["rows"] == ring.check(data)
    assert len(summary["rows"]) == 15 and len(data.splitlines()) == 30
    assert all(row["within"] for name, row in summary["rows"].items() if name != "stress")
    with pytest.raises(ValueError, match="digest"):
        ring.replay(binary, "0"*64, tmp_path / "wrong")
    with pytest.raises(ValueError, match="verdict"):
        ring.replay(binary, pin, tmp_path / "wrong", Path(__file__))
    with pytest.raises(FileExistsError):
        ring.replay(binary, pin, binary.parent / "out")
    request = ring.request()
    for raw in (b"", request.splitlines()[0] + b" 1\n", b"5 0 0 2 3 4 " + request.splitlines()[0]):
        result = subprocess.run([binary], input=raw, capture_output=True, timeout=5)
        assert result.returncode == 2 and not result.stdout


@pytest.mark.parametrize("change", ["cross", "share", "overwrite", "cutoff", "sentinel",
                                    "rounding", "nan", "missing", "extra"])
def test_faults_in_observed_rows(observed, change):
    from bench import ring_geometry as ring

    _, _, _, output = observed
    rows = [line.split() for line in output.splitlines()]
    w = lambda x: str(ring.bits(x)).encode()
    cases = ring.panel()
    if change in ("cross", "share"):
        # Change the zero and old results together so an addition-only check cannot detect it.
        value, g = ring.reference(cases["five"])
        tilt = ring.reference(cases["five-center"])[1][3][2]
        fault = float(tilt if change == "share" else g[3][2] - 2*tilt)
        rows[0][12] = w(fault)
        rows[1][12] = w(fault + ring.prior(cases["five"])[3][2])
    elif change == "overwrite":
        rows[1] = rows[0]
    elif change == "cutoff":
        for j in (0, 1):
            rows[2*list(cases).index("equal")+j] = rows[2*list(cases).index("below")+j]
    elif change == "sentinel":
        rows[0][4] = w(-0.)
    elif change == "rounding":
        rows[1][12] = str(int(rows[1][12])+1).encode()
    elif change == "nan":
        rows[0][0] = w(float("nan"))
    elif change == "missing":
        rows.pop()
    else:
        rows.append(rows[-1])
    with pytest.raises(ValueError):
        ring.check(b"".join(b" ".join(line) + b"\n" for line in rows))
