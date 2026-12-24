"""Synthetic callbacks for the real Workspace::minimize loop."""
import math
from pathlib import Path
import struct
import subprocess

import pytest

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]


def word(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


@pytest.fixture(scope="module")
def preview(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("line-trial")
    source = tmp / "line.rs"
    host = (ROOT / "physics/src/minimize.rs").as_posix()
    driver = (ROOT / "bench/line_trial.rt").read_text()
    assert driver.startswith('#![dialect(Rust)]\n')
    source.write_text(render(ROOT) + f'\n#[path="{host}"] pub mod minimize;\n'
                      + driver.split("\n", 1)[1].replace("use physics::minimize::", "use crate::minimize::")
                      .replace("fn main() -> u8", "fn run_driver() -> u8")
                      + "\nfn main() { std::process::exit(run_driver() as i32); }\n")
    program = tmp / "line"
    subprocess.run(["rustc", "--edition=2024", "-C", "overflow-checks=yes", "-O",
                    source, "-o", program], check=True, timeout=90)
    return program


def cases():
    # Independent one-dimensional trial positions. The first inverse Hessian
    # is 1 and unchanged accepted gradients leave it unchanged (y = 0).
    delta = 2.**-26
    adjacent = math.nextafter(1., 0.)
    assert 1. - 1e-4*delta**2 == 1.
    yield ("equal", 1, [(1., delta), (1., 9.), (adjacent, 2.)],
           [0., -delta, -delta/2], (-delta/2, adjacent, 2., 1, "iterations"))
    # A second equality trap starts above Search's 1e-5 tolerance.
    g, energy = 2.**-16, 2.**20
    below = math.nextafter(energy, 0.)
    assert g*g > 1e-5**2 and energy - 1e-4*g*g == energy
    yield ("large-equal", 1, [(energy, g), (energy, 9.), (below, 2.)],
           [0., -g, -g/2], (-g/2, below, 2., 1, "iterations"))
    yield ("norm", 1, [(5., 1.), (4., math.nan), (3., math.inf), (2., 2.**512), (1., -2.)],
           [0., -1., -.5, -.25, -.125], (-.125, 1., 2., 1, "iterations"))
    yield ("missing", 1, [(5., 1.), None, (math.nan, 0.), (-math.inf, 0.), (4., 0.)],
           [0., -1., -.5, -.25, -.125], (-.125, 4., 0., 1, "gradient"))
    # Equality at the rounded threshold is accepted if energy strictly decreased.
    yield ("threshold", 1, [(1., 1.), (.99999, 0.), (.99995, 3.)],
           [0., -1., -.5], (-.5, .99995, 3., 1, "iterations"))
    attempts = [-2.**-i for i in range(16)]
    yield ("last", 1, [(5., 1.)] + [None]*15 + [(4., 2.)],
           [0., *attempts], (attempts[-1], 4., 2., 1, "iterations"))
    yield ("exhausted", 1, [(5., 1.)] + [(6., -8.)]*16,
           [-0., *attempts], (-0., 5., 1., 0, "line-search"))
    # The second line search must retain the accepted step, not the initial state.
    yield ("after", 2, [(5., 1.), None, (4., 1.)] + [(3., math.inf)]*16,
           [0., -1., -.5, *[-.5 + x for x in attempts]], (-.5, 4., 1., 1, "line-search"))
    # All 16 displacements round to zero. Only the initial evaluation is called.
    yield ("unevaluated", 1, [(5., 1.)], [2.**64], (2.**64, 5., 1., 0, "line-search"))


def packet(case):
    _, limit, replies, visits, _ = case
    fields = [word(visits[0]), limit, len(replies)]
    for reply in replies:
        fields.extend([0] if reply is None else [1, *map(word, reply)])
    return (" ".join(map(str, fields)) + "\n").encode("ascii")


def check(program, case):
    name, _, replies, visits, (x, energy, norm, steps, stop) = case
    assert len(visits) == len(replies)
    result = subprocess.run([program], input=packet(case), capture_output=True, timeout=10)
    assert result.returncode == 0 and not result.stderr, (name, result)
    expected = "".join(f"visit {word(p)}\n" for p in visits)
    expected += f"end {word(x)} {word(energy)} {word(norm)} {steps} {len(visits)} {stop}\n"
    assert result.stdout == expected.encode("ascii"), name


@pytest.mark.parametrize("case", list(cases()), ids=lambda row: row[0])
def test_line_trial(preview, case):
    check(preview, case)


@pytest.mark.parametrize("invalid", [
    b"0 1 1 0",                        # invalid initial evaluation
    b"0 1 1 1 0 4607182418800017408",  # missing responses
    b"0 1 2 1 0 0 0",                  # unused response
    b"0 1 1 1 0 0 1",                  # trailing word
    b"0 1 1 1 0 9218868437227405312",  # infinite initial gradient
])
def test_refuse_unmatched_script(preview, invalid):
    result = subprocess.run([preview], input=invalid, capture_output=True, timeout=10)
    assert result.returncode == 2 and result.stdout == b""


MUTATIONS = (
    ("matches", "live s a && (a.arm && finite (norm a.next))", "live s a && a.arm"),
    ("matches", "live s a && (a.arm && finite (norm a.next))", "live s a && finite (norm a.next)"),
    ("rejected", "cond (keep s a) (true, a.next) (scan s rest)",
                 "cond (keep s a) (true, a.next) (scan a.next rest)"),
    ("exhausted", "scan s rows ≡ (false, s)", "scan s rows ≡ (true, s)"),
    ("decreases", "val a.next.energy < val s.energy", "val s.energy < val a.next.energy"),
    ("ordered", "(a ∷ rest) = cond (keep s a) (true, a.next)",
                "(a ∷ rest) = cond (keep s a) (true, s)"),
    ("budget", "trials s p = schedule 16 s p unit", "trials s p = schedule 15 s p unit"),
    ("halved", "∷ schedule n s p (product alpha half)", "∷ schedule n s p alpha"),
    ("equal", "eligible s a ≡ false\nequal s", "eligible s a ≡ true\nequal s"),
    ("bad_norm", "eligible s a ≡ false\nbad_norm s", "eligible s a ≡ true\nbad_norm s"),
    ("witness", "diff x (product alpha d) ∷ shift", "diff (product alpha d) x ∷ shift"),
)


def test_direct_mutations_are_unique():
    source = (ROOT / "roundoff/src/LineTrial.antt").read_text()
    for name, old, new in MUTATIONS:
        assert f"pub {name} :" in source
        assert source.count(old) == 1 and old != new
