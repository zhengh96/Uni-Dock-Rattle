"""Synthetic RD3 in the actual development Search loop, plus direct replay faults."""
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from bench.ring_overlap import rd3
from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("size", [5, 6])
def test_three_updates_with_a_gap(size):
    from bench import ring_overlap as o
    from bench.ring_geometry import reference

    cases = o.history(size)
    assert [0 in c.ids for c in cases] == [True, True, False, True]
    assert len({c.points for c in cases}) == 1
    assert all(len(set(c.ids)) == len(c.ids) == size for c in cases)
    for case in cases:
        e, gradient = reference(case)
        assert e < 0 and any(gradient[0]) == (0 in case.ids)


def test_signed_zero_preservation_and_stale_write():
    from bench import ring_overlap as o
    from bench.ring_geometry import reference

    case = o.history(5)[2]
    _, g = reference(case)
    delta = [float(v) for row in g for v in row]
    old = [-0., 2., 1.] + [3.] * 15
    after = old[:3] + [v+3 for v in delta[3:]]
    o.write(case, old, delta, after)
    for index in (0, 1, 3):
        corrupt = after.copy()
        corrupt[index] = delta[index]
        with pytest.raises(ValueError, match="field"):
            o.write(case, old, delta, corrupt)


SEARCH = """
fn main() {
    use objective::{Bias, RingWeights, Search};
    for line in std::io::stdin().lines() {
        let batch = input::parse(&line.unwrap()).unwrap();
        let item = &batch.inputs[0];
        assert!(item.ligand.pairs.is_empty() && batch.receptor.heavy.is_empty());
        let search = Search {
            lig: &item.ligand, rec: &batch.receptor, angular: false, inner: None,
            weights: vina::SEARCH, bias: Bias::Alignment(0.5), anchors: &item.anchors,
            rings: &item.rings, ring_weights: RingWeights { k: 3., slope: 2., midpoint: 3. },
        };
        let mut field = vec![[f64::NAN; 3]; item.xyz.len()];
        let e = search.cartesian(&item.xyz, &mut field);
        print!("{}", e.to_bits());
        for v in field { print!(" {} {} {}", v[0].to_bits(), v[1].to_bits(), v[2].to_bits()); }
        println!();
    }
}
"""


@pytest.mark.parametrize("drop_history", [None, "clear", "stale"])
def test_real_search_prefixes(tmp_path, drop_history):
    shutil.copytree(ROOT/"physics/src", tmp_path/"physics/src")
    if drop_history:
        source = tmp_path/"physics/src/objective.rs"
        text = source.read_text()
        needle = "for ring in self.rings {"
        assert text.count(needle) == 1
        change = (needle+" g.fill([0.0; 3]);" if drop_history == "clear" else
                  "let prior = g[0]; for (step, ring) in self.rings.iter().enumerate() {"
                  " if step == 1 { g[0] = prior; }")
        source.write_text(text.replace(needle, change))
    program = compile_probe(tmp_path)
    run_prefixes(tmp_path, program, drop_history)


def compile_probe(tmp_path):
    (tmp_path/"kernels.rs").write_text(render(ROOT))
    modules, sep, _ = (ROOT/"bench/dev_search.rs").read_text().partition("use std::io::")
    assert sep
    path = tmp_path/"bench/overlap.rs"
    path.parent.mkdir()
    path.write_text(modules + SEARCH)
    program = tmp_path/"probe"
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1", path, "-o", program],
                   cwd=tmp_path, env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(tmp_path)),
                   check=True, timeout=90)
    return program


def run_prefixes(tmp_path, program, drop_history):
    from bench import ring_overlap as o
    from bench.ring_geometry import _decode

    for size in (5, 6):
        cases = o.history(size)
        inputs = [rd3(cases, True, cases[:i]) for i in range(5)]
        inputs.extend(rd3(cases, False, [case]) for case in cases)
        raw = "".join(inputs).encode()
        run = subprocess.run([program], input=raw, capture_output=True, timeout=10)
        (tmp_path/f"{size}.request").write_bytes(raw)
        (tmp_path/f"{size}.stdout").write_bytes(run.stdout)
        assert run.returncode == 0 and not run.stderr
        rows = [_decode(r, 1+3*(size+1)) for r in run.stdout.splitlines()]
        assert len(rows) == 9
        assert rows[0] == [3.75, 5.625]+[0.]*(3*size+2)
        if drop_history == "stale":
            # Keep the anchor and the first complete prefix correct. The
            # second write alone must discriminate a stale atom-zero field.
            expected = [[a+b for a, b in zip(rows[0], rows[5], strict=True)]]
            expected.append([a+b for a, b in zip(expected[0], rows[6], strict=True)])
            assert rows[1] == expected[0]
            assert rows[2][0] == expected[1][0] and rows[2][4:] == expected[1][4:]
            assert rows[2][1:4] != expected[1][1:4]
        if drop_history:
            with pytest.raises(ValueError, match="field"):
                o.prefixes(cases, rows[:5], rows[5:])
        else:
            assert len(o.prefixes(cases, rows[:5], rows[5:])) == 4


def test_development_archive_and_negative_controls(tmp_path):
    from bench import ring_overlap as o
    from tests.test_ring_geometry import build

    assert o.PLAN == sha256((ROOT/"docs/ring-overlap.md").read_bytes().split(b"\n## Results")[0]).hexdigest()
    binary, pin = build(tmp_path)
    with pytest.raises(ValueError):
        o.capture(tmp_path, tmp_path/"not-native")
    out = tmp_path/"records"
    digest = o.collect(binary, out, pin)
    assert o.verify(out, pin, digest)["program"] == pin
    with pytest.raises(ValueError, match="digest"):
        o.verify(out, pin, "0"*64)
    for name in ("request", "stdout", "stderr", "exit"):
        record = out/"5-4"/name
        saved = record.read_bytes()
        record.write_bytes((out/"5-1"/name).read_bytes() if name in ("request", "stdout") else b"1\n")
        with pytest.raises(ValueError):
            o.verify(out, pin, digest)
        record.write_bytes(saved)
