"""Open scalar controls, with altered solvers confined to disposable development copies."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import subprocess

import pytest

from scripts.dev_dialect import render
from tests.test_line_trial import packet, preview, word


ROOT = Path(__file__).resolve().parents[1]
# Inputs are all exact dyadics. Include rejected trials in callback order.
CASES = {
    "half": ([(4., 2.), (1., 1.), (0., 0.)], [4., 2., 0.]),
    "shifted": ([(2., -1.), (1.125, -.75), (0., 0.)], [-2., -1., 2.]),
    "third": ([(1.5, 3.), (6., -6.), (.375, -1.5), (0., 0.)], [1., -2., -.5, 0.]),
    "fifth": ([(2.5, 5.), (40., -20.), (5.625, -7.5), (.15625, -1.25),
               (5 * 2.**-107, 5 * 2.**-53)], [1., -4., -1.5, -.25, 2.**-53]),
    "negative": ([(-1., -1.), (-2.25, -1.5), (-5.0625, -2.25)], [2., 3., 4.5]),
}


@pytest.mark.parametrize("name", CASES)
def test_signed_quadratic_and_complete_reply(name):
    from bench.bfgs_step import expected, request, second

    replies, visits = CASES[name]
    assert request(name) == packet((name, 2, replies, visits, None))
    assert word(second(name)) == word(visits[-1])
    energy, gradient = replies[-1]
    reason = "gradient" if gradient == 0 else "iterations"
    end = f"end {word(visits[-1])} {word(energy)} {word(abs(gradient))} 2 {len(visits)} {reason}\n"
    assert expected(name) == ("".join(f"visit {word(x)}\n" for x in visits) + end).encode()


def test_real_secant_can_disagree_with_stored_step():
    from bench.bfgs_step import second

    s = Fraction(-1, 4) - 1
    y = Fraction(-5, 4) - 5
    assert Fraction(-1, 4) - (s / y) * Fraction(-5, 4) == 0
    assert second("fifth") == 2.**-53
    assert second("fifth", "scale-only") == 0.
    assert second("fifth", "identity") == 1.


def test_unmodified_development_solver(preview):
    from bench.bfgs_step import expected, request

    for name in CASES:
        run = subprocess.run([preview], input=request(name), capture_output=True, timeout=10)
        assert (run.returncode, run.stderr, run.stdout) == (0, b"", expected(name))


CHANGES = {
    "identity": ("if !scaled {", "if curvature > 0.0 { continue; }\n            if !scaled {"),
    "unscaled": ("if !scaled {", "if false && !scaled {"),
    "scale-only": ("multiply(&self.h, &self.y, &mut self.hy);",
                   "if curvature > 0.0 { continue; }\n            multiply(&self.h, &self.y, &mut self.hy);"),
}


@pytest.mark.parametrize("mode", CHANGES)
def test_first_diverging_coordinate(tmp_path, mode):
    from bench.bfgs_step import expected, request, second

    host = (ROOT / "physics/src/minimize.rs").read_text()
    old, new = CHANGES[mode]
    assert host.count(old) == 1
    (tmp_path / "minimize.rs").write_text(host.replace(old, new))
    driver = (ROOT / "bench/line_trial.rt").read_text().split("#![dialect(Rust)]\n")[1]
    source = render(ROOT) + "\npub mod minimize;\n" + driver.replace("use physics::", "use crate::")
    source = source.replace("fn main() -> u8", "fn entry() -> u8")
    (tmp_path / "main.rs").write_text(source + "\nfn main() { std::process::exit(i32::from(entry())); }\n")
    exe = tmp_path / "probe"
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1", "main.rs", "-o", exe],
                   cwd=tmp_path, check=True, timeout=90)
    changed = set()
    for name in CASES:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "request").write_bytes(request(name))
        proc = subprocess.run([exe], input=request(name), capture_output=True, timeout=10)
        (folder / "stdout").write_bytes(proc.stdout)
        (folder / "stderr").write_bytes(proc.stderr)
        (folder / "exit").write_text(f"{proc.returncode}\n")
        assert proc.returncode == 0 and not proc.stderr
        rows = proc.stdout.splitlines()
        assert rows[:-2] == expected(name).splitlines()[:-2]
        assert rows[-2] == f"visit {word(second(name, mode))}".encode()
        if rows[-2] != expected(name).splitlines()[-2]:
            changed.add(name)
        else:
            assert proc.stdout == expected(name)
    assert changed == {"identity": {"half", "shifted", "third", "fifth"},
                       "unscaled": {"third", "fifth"}, "scale-only": {"fifth"}}[mode]


def test_wrong_image_has_no_native_receipt(tmp_path):
    from bench.bfgs_step import capture

    target = tmp_path / "new"
    with pytest.raises(ValueError, match="digest"):
        capture(Path(__file__), target)
    assert not target.exists()


def test_refuse_rewritten_result_even_if_rehashed(tmp_path):
    from bench.bfgs_step import expected, request, review, verify

    for name in CASES:
        folder = tmp_path / name
        folder.mkdir()
        for file, content in [("request", request(name)), ("stdout", expected(name)),
                              ("exit", b"0\n"), ("stderr", b"")]:
            (folder / file).write_bytes(content)
    receipt = tmp_path / "receipt.json"
    receipt.write_bytes(review(tmp_path))
    pin = sha256(receipt.read_bytes()).hexdigest()
    assert verify(tmp_path, pin)["cases"].keys() == CASES.keys()
    with pytest.raises(ValueError, match="digest"):
        verify(tmp_path, "0" * 64)
    for file, change in [("exit", b"2\n"), ("stderr", b"unexpected"), ("request", request("half")),
                         ("stdout", expected("fifth").replace(b"iterations", b"gradient")),
                         ("stdout", expected("fifth").replace(f"visit {word(2.**-53)}".encode(), b"visit 0"))]:
        path = tmp_path / "fifth" / file
        original = path.read_bytes()
        path.write_bytes(change)
        with pytest.raises(ValueError, match="fifth"):
            review(tmp_path)
        path.write_bytes(original)
    (tmp_path / "extra").mkdir()
    with pytest.raises(ValueError):
        verify(tmp_path, pin)
