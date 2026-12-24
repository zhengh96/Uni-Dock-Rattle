"""Hand coordinates, independent reply words and development-only counterfactuals."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import subprocess

import pytest

from scripts.dev_dialect import render
from tests.test_line_trial import packet, preview, word


ROOT = Path(__file__).resolve().parents[1]
B, Z, S = 2.**-80, 2.**-81, 2.**-45
D = 2.**180
CASES = {
    "factor": (2.**90, -2.**90),
    "entry": (2.**87 - 2.**35, 2.**35 - 2.**87),
    "positive": (2.**86 - 2.**35, Z + 2.**-96),
    "unit": (2., -2.),
}


def hand(name):
    g, last = CASES[name]
    if name == "unit":
        visits = [-1., 0., 2.**-55, last]
        replies = [(3., -1.), (2., -2.**-55), (1., g), (0., 0.)]
        limit = 3
    else:
        visits = [B, 0., B, Z, Z + S, last]
        replies = [(4*D, B), (3*D, -1.), (4*D, B), (2*D, -2.**35), (D, g), (0., 0.)]
        limit = 4
    out = "".join(f"visit {word(v)}\n" for v in visits)
    out += f"end {word(last)} 0 0 {limit} {len(visits)} gradient\n"
    return packet((name, limit, replies, visits, None)), out.encode("ascii")


@pytest.mark.parametrize("name", CASES)
def test_native_predictions_on_development_copy(preview, name):
    from bench import bfgs_reset as panel

    raw, expected = hand(name)
    assert (panel.request(name), panel.expected(name)) == (raw, expected)
    proc = subprocess.run([preview], input=raw, capture_output=True, timeout=10)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, expected, b"")


def test_rounded_factor_and_entry_have_distinct_causes():
    from bench.bfgs_reset import predict

    factor = predict("factor")
    assert factor["decisions"] == [True, False, True, True, True]
    assert factor["h"] == [B, B, 0]
    assert factor["s"] == S and factor["y"] == 2**90
    assert (factor["hy"], factor["rho"], factor["factor"]) == (1024, S, 1024)
    assert factor["secant"] == Q(1, 2**135)
    assert factor["exact_entry_on_factor"] == 0
    assert factor["ideal_trial"] == Z
    assert factor["kept_trial"] == S - 1024
    entry = predict("entry")
    assert entry["secant"] == entry["exact_entry_on_factor"] == Q(1, 2**132)
    assert entry["h"] == [B, B, 0]
    positive = predict("positive")
    assert positive["secant"] == positive["h"][-1] == Q(1, 2**131)
    unit = predict("unit")
    assert unit["h"] == [1, 0]
    assert unit["kept_trial"] == unit["visits"][-1]
    for name in CASES:
        model = predict(name)
        assert (model["ideal_trial"] == model["visits"][-1]) == (name == "positive")


@pytest.mark.parametrize("mode", ["retain", "no-reset"])
def test_disposable_interventions(tmp_path, mode):
    from bench.bfgs_reset import predict

    old, new = {
        "retain": ("self.h[i*n+j] = h;", "if h == 0.0 { continue; } self.h[i*n+j] = h;"),
        "no-reset": ("descent <= 0.0", "descent < 0.0"),
    }[mode]
    host = (ROOT / "physics/src/minimize.rs").read_text()
    assert host.count(old) == 1
    (tmp_path / "minimize.rs").write_text(host.replace(old, new))
    driver = (ROOT / "bench/line_trial.rt").read_text().split("#![dialect(Rust)]\n")[1]
    source = render(ROOT) + "\npub mod minimize;\n" + driver.replace("use physics::", "use crate::")
    source = source.replace("fn main() -> u8", "fn entry() -> u8")
    (tmp_path / "main.rs").write_text(source + "\nfn main() { std::process::exit(i32::from(entry())); }\n")
    exe = tmp_path / "probe"
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1", "main.rs", "-o", exe],
                   cwd=tmp_path, check=True, timeout=90)
    for name in CASES:
        raw, expected = hand(name)
        folder = tmp_path / name
        folder.mkdir()
        (folder / "request").write_bytes(raw)
        proc = subprocess.run([exe], input=raw, capture_output=True, timeout=10)
        (folder / "stdout").write_bytes(proc.stdout)
        (folder / "stderr").write_bytes(proc.stderr)
        (folder / "exit").write_text(f"{proc.returncode}\n")
        assert not proc.stderr
        if name == "positive" or (mode == "retain" and name == "unit"):
            assert (proc.returncode, proc.stdout) == (0, expected)
        elif mode == "no-reset":
            assert (proc.returncode, proc.stdout) == (2, b"")
        else:
            assert proc.returncode == 0
            rows = proc.stdout.splitlines()
            assert rows[:-2] == expected.splitlines()[:-2]
            assert rows[-2] == f"visit {word(predict(name)['kept_trial'])}".encode()
            assert rows[-2] != expected.splitlines()[-2]


def test_frozen_inputs_and_forged_reset(tmp_path):
    from bench import bfgs_reset as panel

    assert set(panel.NAMES) == set(CASES)
    assert panel.PLAN == sha256((ROOT / "docs/bfgs-reset-plan.md").read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="digest"):
        panel.capture(Path(__file__), tmp_path / "never")
    for name in CASES:
        folder = tmp_path / name
        folder.mkdir()
        raw, stdout = hand(name)
        for f, data in zip(("request", "stdout", "stderr", "exit"), (raw, stdout, b"", b"0\n")):
            (folder / f).write_bytes(data)
    receipt = tmp_path / "receipt.json"
    receipt.write_bytes(panel.review(tmp_path))
    pin = sha256(receipt.read_bytes()).hexdigest()
    panel.verify(tmp_path, pin)
    with pytest.raises(ValueError, match="digest"):
        panel.verify(tmp_path, "0"*64)
    path = tmp_path / "factor/stdout"
    raw = path.read_bytes()
    for file, data in [(path, raw.replace(str(word(-2.**90)).encode(), str(word(Z)).encode())),
                       (tmp_path / "factor/exit", b"2\n"), (tmp_path / "factor/request", hand("unit")[0]),
                       (tmp_path / "factor/stderr", b"warning")]:
        original = file.read_bytes()
        file.write_bytes(data)
        with pytest.raises(ValueError, match="factor"):
            panel.verify(tmp_path, pin)
        file.write_bytes(original)
    (tmp_path / "extra").mkdir()
    with pytest.raises(ValueError):
        panel.verify(tmp_path, pin)
