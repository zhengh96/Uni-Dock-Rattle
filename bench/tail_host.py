"""Synthetic Cartesian tail event checks on isolated Rust development exports."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]
SMALL = 2**-50 / 15
RINGS = (SMALL, 0.5, 1.0)  # Strength 1/2 marks the perpendicular ring.


@dataclass(frozen=True)
class Case:
    bias: str
    weight: float
    share: float | None = 2.
    rings: tuple = RINGS


CASES = {
    "off": Case("off", -0.),
    "empty": Case("off", 0.5, None),
    "gaussian": Case("gaussian", +0.),
    "small_first": Case("alignment", 0.5),
    "large_first": Case("alignment", 0.5, rings=RINGS[::-1]),
    "rounded": Case("alignment", 1 - 2**-27, 1 + 2**-27, (1., 1/15)),
    "subnormal": Case("gaussian", -(2**-1074), 0.5),
}


def request(name, case):
    points = [(-1, 0), (-1, 1), (1, 1), (1, 0), (1, -1), (-1, -1)]
    data = [name, case.bias, str(case.weight), "RD3 -8 -8 -8 8 0.5 8 0",
            "1 0 0 0 0", "32 0 0 6 0 2 0 0", "1", f"6 0 0 0 {int(case.share is not None)}"]
    data.extend(f"{x} {y} 0 6 0 2 0 1" for x, y in points)
    if case.share is not None:
        data.append(f"0 1 2 3 1 0 {case.share}")
    data.extend([f"1 {len(case.rings)}", "0 -1 0 0 1 1" if case.bias == "gaussian"
                 else f"0 -1 0 1 {1/3} 1"])
    for strength in case.rings:
        normal = "1 0 0" if strength == 0.5 else "0 0 1"
        data.append(f"6 0 1 2 3 4 5 0 0 1 {normal} {strength}")
    return " ".join(data + ["0"]) + "\n"


def word(value):
    return str(struct.unpack(">Q", struct.pack(">d", value))[0])


def event(label, *values):
    return " ".join([label, *map(word, values)])


def reference(case):
    # Closed forms at the fixed geometry. Round each exact rational operation
    # separately, retaining the negative sign on the perpendicular ring's zero.
    rows = []

    def add(prior, term):
        result = float(Fraction(prior) + Fraction(term))
        rows.append(event("add", prior, term, result))
        return result

    bias = 0.
    if case.bias != "off":
        bias = add(0., 5. if case.bias == "alignment" else 1.)
    rows.append(event("bias " + case.bias, bias))
    total = add(10., bias)
    if case.bias == "alignment":
        for strength in case.rings:
            term = -0. if strength == 0.5 else -float(15 * Fraction(strength))
            rows.append(event("ring", strength, 1., term))
            total = add(total, term)
    if case.weight != 0:
        rows.append(f"strain {word(case.weight)} {int(case.share is not None)}")
        subtotal = 0. if case.share is None else add(0., case.share)
        rows.append(event("subtotal", subtotal))
        product = float(Fraction(case.weight) * Fraction(subtotal))
        result = float(Fraction(total) + Fraction(product))
        rows.append(event("finish", total, case.weight, subtotal, product, result))
        total = result
    return rows + [event("end", total)]


def expected():
    return {name: reference(case) for name, case in CASES.items()}


def verify(rows):
    if list(rows) != list(CASES):
        raise ValueError("missing, reordered or extra case")
    for name, events in expected().items():
        if rows[name] != events:
            raise ValueError(f"{name} tail events differ")


BIAS = "energy = accumulate(energy, self.bias.accumulate(self.anchors, lig, x, g));"
FAULTS = {
    "skip_bias": (BIAS, "if !matches!(self.bias, Bias::Off) { " + BIAS + " }"),
    "skip_add": (BIAS, "let b = self.bias.accumulate(self.anchors, lig, x, g);"
                 " if b != 0.0 { energy = accumulate(energy, b); }"),
    "empty_strain": ("if w.torsion_strain != 0.0 {",
                     "if w.torsion_strain != 0.0 && !lig.penalties.is_empty() {"),
    "positive_only": ("if w.torsion_strain != 0.0 {", "if w.torsion_strain > 0.0 {"),
    "reverse": ("for ring in self.rings {", "for ring in self.rings.iter().rev() {"),
    "fuse": ("(weighted, prior + weighted)", "(weighted, weight.mul_add(subtotal, prior))"),
}


def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"expected one source match for {before}")
    return text.replace(before, after)


def build(folder, variant):
    source = folder / "physics/src"
    shutil.copytree(ROOT / "physics/src", source)
    kernels = render(ROOT)
    command = ["rustc", "--edition=2024", "-C", "codegen-units=1", "bench/tail_host.rs", "-o", "probe"]
    if variant != "plain":
        command.extend(["--cfg", "observe"])
        # Rename callees only. The positive trace keeps both Search methods intact.
        kernels = once(kernels, "pub fn accumulate(", "pub fn raw_add(")
        kernels = once(kernels, "pub fn strain_finish(", "pub fn raw_finish(")
        torsion = source / "torsion.rs"
        torsion.write_text(once(torsion.read_text(), "pub fn strain(", "pub fn raw_strain(")
                           + "\npub use crate::observed::strain;\n")
        host = source / "objective.rs"
        body = once(host.read_text(), "pub fn accumulate(", "pub fn raw_bias(")
        body = once(body, "pub fn add_gradient(", "pub fn raw_ring(")
        if variant == "fuse":
            kernels = once(kernels, *FAULTS[variant])
        elif variant != "trace":
            body = once(body, *FAULTS[variant])
        host.write_text(body)
    (folder / "kernels.rs").write_text(kernels)
    (folder / "bench").mkdir()
    prefix, sep, _ = (ROOT / "bench/dev_search.rs").read_text().partition("use std::io::")
    if not sep:
        raise ValueError("missing module boundary")
    (folder / "bench/tail_host.rs").write_text(prefix + (ROOT / "bench/tail_host.rs").read_text())
    with (folder / "build.log").open("xb") as log:
        subprocess.run(command, cwd=folder, env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(folder)),
                       stdout=log, stderr=subprocess.STDOUT, timeout=60, check=True)


def decode(data):
    if not data.startswith(b"case ") or not data.endswith(b"\n"):
        raise ValueError("invalid record boundaries")
    cases = {}
    for block in data[5:].decode("ascii").split("\ncase "):
        name, *lines = block.splitlines()
        if name in cases or not lines or not lines[-1].startswith("end "):
            raise ValueError("duplicate or truncated case")
        # Skip only coordinate-sum and wall additions before the bias entry.
        # Missing bias in a mutant still exposes its subsequent strain calls.
        index = 0
        while re.fullmatch(r"add( [0-9]+){3}", lines[index]):
            index += 1
        if "tail" in lines:
            if lines[index] != "tail":
                raise ValueError("unexpected event before bias")
            index += 1
        cases[name] = lines[index:]
    return cases


def check(results):
    verify(results["trace"])
    baseline = results["trace"]
    if results["plain"] != {k: [v[-1]] for k, v in baseline.items()}:
        raise ValueError("unobserved control differs")
    # Check the full intervention footprint, including unchanged controls.
    for variant, events, words in [
        ("skip_bias", ["off", "empty"], []),
        ("skip_add", ["off", "empty"], []),
        ("empty_strain", ["empty"], []),
        ("positive_only", ["subnormal"], []),
        ("reverse", ["small_first", "large_first", "rounded"], ["small_first", "large_first"]),
        ("fuse", ["rounded"], ["rounded"]),
    ]:
        rows = results[variant]
        if (list(rows) != list(CASES)
                or [k for k in CASES if rows[k] != baseline[k]] != events
                or [k for k in CASES if rows[k][-1] != baseline[k][-1]] != words):
            raise ValueError(f"{variant} intervention mismatch")


def capture(destination):
    destination = destination.resolve()
    destination.mkdir()
    data = "".join(request(k, v) for k, v in CASES.items()).encode()
    (destination / "request").write_bytes(data)
    results = {}
    for variant in ("plain", "trace", *FAULTS):
        folder = destination / variant
        build(folder, variant)
        run = subprocess.run([folder / "probe"], input=data, capture_output=True, timeout=10)
        (folder / "stdout").write_bytes(run.stdout)
        (folder / "stderr").write_bytes(run.stderr)
        (folder / "exit").write_text(f"{run.returncode}\n")
        run.check_returncode()
        if run.stderr:
            raise ValueError(f"{variant} probe diagnostics")
        results[variant] = decode(run.stdout)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    out = parser.parse_args().destination
    results = capture(out)
    check(results)
    for variant in results:
        print(variant, sha256((out / variant / "stdout").read_bytes()).hexdigest())
