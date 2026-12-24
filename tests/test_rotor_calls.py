"""Replay the synthetic RD3 panel and challenge the observed call boundaries."""

import os
import shutil
import subprocess

import pytest

from bench import rotor_calls as rc


@pytest.fixture(scope="module")
def capture(tmp_path_factory):
    folder = tmp_path_factory.mktemp("rotor") / "run"
    result = rc.capture(folder)
    assert rc.replay(folder) == result
    return folder


def test_real_groups_and_zero_call_paths(capture):
    result = rc.replay(capture)
    assert len(result) == 8
    assert result["sparse"] == dict(groups=3, skipped=1, calls=3, saved=3, pairs=2, status=0)
    assert result["empty"]["groups"] == result["empty"]["calls"] == 0
    assert result["no-rotors"]["groups"] > 0 and result["no-rotors"]["calls"] == 0
    assert result["invalid"]["status"] == 2 and result["invalid"]["calls"] == 0
    assert result["override"]["skipped"] == 1 < result["walk"]["skipped"]
    assert (result["override"]["calls"], result["reverse"]["calls"]) == (25, 24)
    assert (capture / "override/plain.out").read_bytes() == (capture / "reverse/plain.out").read_bytes()
    for case, mol in rc.fixtures().items():
        counts = result[case]
        full = len(mol.torsions) * (counts["groups"] - counts["skipped"])
        assert counts["calls"] + counts["saved"] == full
        path = capture / case
        assert (path / "plain.out").read_bytes() == (path / "observed.out").read_bytes()
    lines = (capture / "sparse/observed.err").read_text().splitlines()
    start = lines.index("group 0 3 1")
    assert lines[start:] == [
        "group 0 3 1", "group 0 4 0", "call 0 01010", "call 1 11101", "push 0 0 4",
        "group 3 4 0", "call 0 11011", "push 1 3 4", "end 2"]


@pytest.mark.parametrize("old,new", [
    ("rotor 0 2 0 1 3", "rotor 0 2 1 0 3"), ("state 0 0 -1", "state 0 0 1"),
    ("mobile 0 0\n", ""), ("exclude 3 0", "exclude 0 3"),
    ("group 0 3 1\n", ""), ("group 0 3 1", "group 0 3 1\ncall 0 01000"),
    ("call 0 01010\n", ""), ("call 0 01010", "call 0 01110"),
    ("call 0 01010\ncall 1 11101", "call 0 11101\ncall 1 01010"),
    ("call 1 11101", "call 1 11100"), ("call 1 11101", "call 2 11101"),
    ("call 1 11101", "call 1 11101\ncall 2 11101"),
    ("push 0 0 4\n", ""), ("push 1 3 4", "push 1 0 4"), ("end 2", "end 1"),
])
def test_reject_corrupt_trace_even_with_identical_output(capture, old, new, tmp_path):
    example = tmp_path / "sparse"
    shutil.copytree(capture / "sparse", example)
    trace = example / "observed.err"
    original = trace.read_text()
    assert original.count(old) == 1
    trace.write_text(original.replace(old, new))
    with pytest.raises(ValueError, match="observed.err"):
        rc.check_case(example, rc.fixtures()["sparse"])


@pytest.mark.parametrize("name,file", [
    ("sparse", "request"), ("no-rotors", "observed.err"), ("empty", "plain.err"),
    ("walk", "observed.out"), ("reverse", "plain.out"), ("invalid", "plain.exit"),
])
def test_bind_request_output_and_failure(capture, tmp_path, name, file):
    dest = tmp_path / name
    shutil.copytree(capture / name, dest)
    path = dest / file
    path.write_bytes(path.read_bytes() + b"0")
    with pytest.raises(ValueError, match=file):
        rc.check_case(dest, rc.fixtures()[name])


def test_both_hosts_returning_the_same_wrong_order_is_a_failure(capture, tmp_path):
    dest = tmp_path / "sparse"
    shutil.copytree(capture / "sparse", dest)
    for arm in ("plain", "observed"):
        path = dest / f"{arm}.out"
        path.write_text(path.read_text().replace("pair 0 4\npair 3 4", "pair 3 4\npair 0 4"))
    with pytest.raises(ValueError, match="plain.out"):
        rc.check_case(dest, rc.fixtures()["sparse"])


def test_refuse_incomplete_or_identical_arms(capture, tmp_path):
    exe = capture / "clean-build/probe"
    with pytest.raises(ValueError, match="both binaries"):
        rc.capture(tmp_path / "incomplete", plain=exe)
    with pytest.raises(ValueError, match="identical binaries"):
        rc.capture(tmp_path / "same", exe, exe)
    with pytest.raises(FileExistsError):
        rc.capture(capture)


def test_inverted_kernel_results_can_preserve_the_same_final_pairs(capture, tmp_path):
    # Change the result consumed by the loop as well as the reported bit.
    copy = tmp_path / "inverted"
    shutil.copytree(capture / "trace-build", copy,
                    ignore=shutil.ignore_patterns("probe", "rustc.log"))
    src = copy / "physics/src/topology.rs"
    text = src.read_text()
    call = "let result = crate::rotor_split("
    assert text.count(call) == 1
    src.write_text(text.replace(call, "let result = !crate::rotor_split("))
    exe = copy / "probe"
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1",
                    "-C", "overflow-checks=yes", copy / "bench/main.rs", "-o", exe],
                   env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(copy)), check=True, timeout=90)
    out = tmp_path / "run"
    with pytest.raises(ValueError, match="sparse/observed.err"):
        rc.capture(out, capture / "clean-build/probe", exe)
    changed = {name for name in rc.fixtures()
               if (out / name / "plain.out").read_bytes() != (out / name / "observed.out").read_bytes()}
    assert changed == {"walk", "override", "reverse"}


def test_instrumentation_requires_reviewed_source_and_fresh_destination(tmp_path):
    path = rc.ROOT / "physics/src/topology.rs"
    original = path.read_bytes()
    wrong = tmp_path / "other.rs"
    wrong.write_bytes(original + b"\n")
    with pytest.raises(ValueError):
        rc.instrument(wrong, tmp_path / "unused")
    with pytest.raises(FileExistsError):
        rc.instrument(path, wrong)
    assert wrong.read_bytes() == original + b"\n"
