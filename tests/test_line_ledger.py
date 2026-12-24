"""Binding controls for the nine synthetic line-search callback scripts."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import pytest

from tests.test_line_trial import cases, packet, preview, word


ROOT = Path(__file__).resolve().parents[1]
CASES = {case[0]: case for case in cases()}


def observed(name):
    _, _, _, visits, (x, e, norm, steps, reason) = CASES[name]
    rows = [f"visit {word(p)}" for p in visits]
    rows.append(f"end {word(x)} {word(e)} {word(norm)} {steps} {len(visits)} {reason}")
    return ("\n".join(rows) + "\n").encode("ascii")


@pytest.mark.parametrize("name,slots,counts", [
    ("equal", [2], [2]), ("large-equal", [2], [2]),
    ("norm", [4], [4]), ("missing", [4], [4]), ("threshold", [2], [2]),
    ("last", [16], [16]), ("exhausted", [16], [16]),
    ("after", [2, 16], [2, 16]), ("unevaluated", [16], [0]),
])
def test_visible_prefix_and_model_slots(name, slots, counts):
    from bench.line_ledger import render

    source, summary = render(name, packet(CASES[name]), observed(name))
    assert summary["model_slots"] == slots
    assert summary["calls"] == counts
    assert source.count("G.certify ") == len(slots)
    assert source.count("G.Checked ") == len(slots)
    if name == "after":
        assert "after_1_result.1" in source
    if name == "norm":
        assert str(word(-2.)) in source  # signed callback, unsigned final norm


@pytest.mark.parametrize("name,index,replacement", [
    ("missing", 1, ""),  # None is still an evaluation
    ("norm", 2, f"visit {word(-1.)}\n"),
    ("after", 3, f"visit {word(-1.)}\n"),  # forgot the first accepted step
    ("after", -1, f"end 0 {word(5.)} {word(1.)} 1 19 line-search\n"),
    ("exhausted", -1, f"end 0 {word(5.)} {word(1.)} 0 17 line-search\n"),
    ("unevaluated", 0, f"visit {word(2.**64)}\n" * 2),
    ("threshold", -1, f"end {word(-.5)} {word(.99995)} {word(3.)} 1 2 iterations\n"),
    ("last", -1, f"end {word(-2.**-15)} {word(4.)} {word(2.)} 1 17 line-search\n"),
])
def test_bad_observations(name, index, replacement):
    from bench.line_ledger import render

    rows = observed(name).splitlines(keepends=True)
    rows[index] = replacement.encode("ascii")
    with pytest.raises(ValueError, match=name):
        render(name, packet(CASES[name]), b"".join(rows))


def test_hidden_gradient_is_bound_by_request():
    from bench.line_ledger import render

    # Same endpoint norm, different gradient at the accepted step.
    request = packet(CASES["norm"]).replace(str(word(-2.)).encode(), str(word(2.)).encode())
    with pytest.raises(ValueError, match="norm"):
        render("norm", request, observed("norm"))
    with pytest.raises(ValueError, match="norm"):
        render("norm", packet(CASES["norm"]), observed("norm").replace(b"\n", b"\r\n"))


def test_unsigned_norm_does_not_identify_callback(preview):
    response = packet(CASES["norm"])
    opposite = response.replace(str(word(-2.)).encode(), str(word(2.)).encode())
    assert opposite != response
    for request in (response, opposite):
        result = subprocess.run([preview], input=request, capture_output=True,
                                check=True, timeout=10)
        assert result.stdout == observed("norm") and result.stderr == b""


def test_capture_and_rebuild(preview, tmp_path):
    from bench.line_ledger import capture, verify

    # Development executable is only a test fixture. The CLI pins the native image.
    digest = sha256(preview.read_bytes()).hexdigest()
    out = tmp_path / "capture"
    pin = capture(preview, out, digest)
    assert verify(out, pin, digest) == json.loads((out / "receipt.json").read_bytes())
    assert (out / "LineReceipts.antt").read_text().count("G.certify ") == 10
    with pytest.raises(FileExistsError):
        capture(preview, out, digest)
    with pytest.raises(ValueError, match="digest"):
        capture(preview, tmp_path / "wrong", "0" * 64)
    with pytest.raises(ValueError, match="digest"):
        verify(out, "0" * 64, digest)
    report = out / "LineReceipts.antt"
    original = report.read_bytes()
    report.write_bytes(original + b"\n")
    with pytest.raises(ValueError):
        verify(out, pin, digest)
    report.write_bytes(original)
    (out / "exhausted" / "exit").write_bytes(b"1\n")
    with pytest.raises(ValueError):
        verify(out, pin, digest)


def test_failure_has_no_certificate(tmp_path):
    from bench.line_ledger import capture

    stub = tmp_path / "fail"
    stub.write_text("#!/bin/sh\necho partial\necho failure >&2\nexit 2\n")
    stub.chmod(0o700)
    out = tmp_path / "failure"
    with pytest.raises(ValueError, match="equal"):
        capture(stub, out, sha256(stub.read_bytes()).hexdigest())
    assert (out / "equal" / "stderr").read_bytes() == b"failure\n"
    assert (out / "equal" / "exit").read_bytes() == b"2\n"
    assert not (out / "receipt.json").exists()
    assert not (out / "LineReceipts.antt").exists()


def test_current_sources_cannot_reuse_a_historical_pin(preview, tmp_path, monkeypatch):
    from bench import line_ledger

    digest = sha256(preview.read_bytes()).hexdigest()
    out = tmp_path / "capture"
    pin = line_ledger.capture(preview, out, digest)
    checkout = tmp_path / "checkout"
    for source in json.loads((out / "receipt.json").read_bytes())["sources"]:
        path = checkout / source
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / source).read_bytes())
    monkeypatch.setattr(line_ledger, "ROOT", checkout)
    line_ledger.verify(out, pin, digest)
    with (checkout / "physics/src/lib.rt").open("ab") as changed:
        changed.write(b"\n// Later physics revision\n")
    with pytest.raises(ValueError, match="reconstructed"):
        line_ledger.verify(out, pin, digest)


MUTATIONS = (
    ("discarded", "(replay s rest)", "(replay a.0 rest)"),
    ("stopped", "cond (L.keep s a) [] (visits s rest)",
                "cond (L.keep s a) (visits s rest) (visits s rest)"),
    ("stopped", "((a.next, a.returned) ∷ tail)", "((a.next, false) ∷ tail)"),
    ("certify", "L.Outcome s (L.trials s p) result", "L.Outcome s [] result"),
    ("aligned", "replay s [] = (false, s)", "replay s [] = (true, s)"),
)


def test_generic_ledger_is_in_the_project_audit():
    from scripts.proof_audit import MUTATIONS as registry

    modules = (ROOT / "roundoff/src/Lib.antt").read_text().splitlines()
    assert modules.count("pub mod LineLedger") == 1
    for theorem, before, after in MUTATIONS:
        assert registry.count(("roundoff", f"DockRoundoff.LineLedger.{theorem}", before, after)) == 1


def test_unique_mutations():
    source = (ROOT / "roundoff/src/LineLedger.antt").read_text()
    for theorem, before, after in MUTATIONS:
        assert source.count(before) == 1 and before != after
        assert f"pub {theorem} :" in source


# Apply only to the generated, independently checked native instance module.
INSTANCE_MUTATIONS = (
    ("equal_1_checked",
     f"energy = of_bits binary64 {word(1.)}; gradient = [ of_bits binary64 {word(9.)} ]; decision = false",
     f"energy = of_bits binary64 {word(1.)}; gradient = [ of_bits binary64 {word(9.)} ]; decision = true"),
    ("missing_1_checked", f"missing_1_visits = [((state {word(-1.)} 0 0), false), ",
     "missing_1_visits = ["),
    ("after_2_checked", "after_2_start = after_1_result.1", "after_2_start = after_1_start"),
    ("exhausted_1_checked", f"exhausted_1_result = (false, (state {word(-0.)} ",
     "exhausted_1_result = (false, (state 0 "),
    ("norm_1_checked", f"norm_1_result = (true, (state {word(-.125)} {word(1.)} {word(-2.)}))",
     f"norm_1_result = (true, (state {word(-.125)} {word(1.)} {word(2.)}))"),
    ("unevaluated_1_checked", "unevaluated_1_visits = []",
     "unevaluated_1_visits = [(unevaluated_1_start, false)]"),
)


def test_unique_instance_mutations():
    from bench.line_ledger import render

    text = "".join(render(name, packet(case), observed(name))[0] for name, case in CASES.items())
    for theorem, before, after in INSTANCE_MUTATIONS:
        assert text.count(before) == 1 and before != after
        assert f"pub {theorem} :" in text
