"""Bounded projected retry. Control the callbacks while running the real Workspace."""
from pathlib import Path
import subprocess

import pytest

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]


DRIVER = """
use std::cell::Cell;
fn main() {
    let mode: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    let mut x = [-0.0];
    let slot = Cell::new(0_usize);
    let mut workspace = minimize::Workspace::new(1);
    let result = workspace.projected(&mut x, 3, 0.1, 0.1,
        |y,g| {
            let i = slot.get();
            println!("E {} {}", i, y[0].to_bits());
            if i == 0 { g[0] = 1.; return Some(4.); }
            if mode != 0 && i == 1 { g[0] = 0.5; return Some(3.); }
            if mode == 2 && i == 49 { g[0] = 0.25; return Some(2.); }
            g[0] = -7.;
            match i % 6 {
                0 => None,
                1 => Some(8.),
                2 => { g[0] = f64::INFINITY; Some(1.) },
                _ => Some(f64::NAN)
            }
        },
        |old,g,t| {
            let i = slot.get()+1;
            slot.set(i);
            println!("P {} {} {} {}", i, old[0].to_bits(), g[0].to_bits(), t[0].to_bits());
            if (mode != 0 && i == 1) || (mode == 2 && i == 49) {
                t[0] = old[0] - 0.0625;
                return true;
            }
            if i % 6 == 3 { return false; }
            if i % 6 == 4 { t[0] = old[0]; }
            true
        }).unwrap();
    println!("R {} {} {} {} {} {:?}", x[0].to_bits(), result.energy.to_bits(),
             result.norm.to_bits(), result.steps, result.evaluations, result.stop);
}
"""


@pytest.fixture(scope="module")
def program(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("projected")
    src = tmp / "projected.rs"
    host = ROOT / "physics/src/minimize.rs"
    src.write_text(render(ROOT) + f'\n#[path="{host.as_posix()}"] mod minimize;\n' + DRIVER)
    exe = src.with_suffix("")
    subprocess.run(["rustc", "--edition=2024", "-C", "overflow-checks=yes", "-O",
                    src, "-o", exe], check=True, timeout=90)
    return exe


def expected(mode):
    from tests.test_line_trial import word
    x, g, e, steps, visits, i = -0., 1., 4., 0, 1, 0
    yield f"E 0 {word(x)}"
    # In one dimension a successful update gives H = s/y. The reset
    # instead restores the initial H=0.05, not the previous secant.
    for direction, slots in ([(.05, 24)] if mode == 0 else
                             [(.05, 1), (.0625, 24), (.025, 24)] +
                             ([(.0625, 24), (.0125, 24)] if mode == 2 else [])):
        for k in range(slots):
            i += 1
            raw = x - direction * 2.**-k
            yield f"P {i} {word(x)} {word(g)} {word(raw)}"
            if mode and i == 1 or mode == 2 and i == 49:
                x -= .0625
                g *= .5
                e -= 1.
                steps += 1
                raw = x
            elif i % 6 in (3, 4):
                continue
            visits += 1
            yield f"E {i} {word(raw)}"
    yield f"R {word(x)} {word(e)} {word(g)} {steps} {visits} LineSearch"


@pytest.mark.parametrize("mode", [0, 1, 2])
def test_projected_retry(program, mode):
    run = subprocess.run([program, str(mode)], timeout=10, check=True, text=True, capture_output=True)
    assert not run.stderr
    assert run.stdout.splitlines() == list(expected(mode))


def test_projected_proof_registration():
    from scripts.proof_audit import MUTATIONS

    mod = ROOT / "roundoff/src/LineIncumbent.antt"
    assert mod.is_file()
    assert "pub mod LineIncumbent" in mod.with_name("Lib.antt").read_text().splitlines()
    targets = [name.split(".")[-1] for module, name, _, _ in MUTATIONS
               if module == "roundoff" and name.startswith("DockRoundoff.LineIncumbent.")]
    assert sorted(targets) == ["budget", "retained", "splice", "witness", "witness", "witness"]
