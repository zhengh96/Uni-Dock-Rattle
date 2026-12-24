"""Six distinct, synthetic vertices. Only the norm evaluation may round."""
import pytest


def test_gate_straddles_with_zero_area_vector_error():
    from bench.ring_threshold import cases, geometry

    rows = [geometry(case) for case in cases()]
    assert rows == [(False, False)]*2 + [(False, True)]*2 + [(True, True)]*3


def test_wrong_equality_rule_and_corrupt_inactive_gradient():
    from bench.ring_threshold import cases, check

    low, _, _, boundary, *_ = cases()
    with pytest.raises(ValueError, match="active"):
        check(boundary, [0.] * 22, [0.] * 22)
    for i in range(22):
        corrupt = [0.] * 22
        corrupt[i] = 1.
        with pytest.raises(ValueError):
            check(low, corrupt, corrupt)
    check(low, [0.] * 22, [0.] * 22)


@pytest.mark.parametrize("skip_equality", [False, True])
def test_cartesian_equality_control(tmp_path, skip_equality):
    import shutil
    import subprocess

    from bench.ring_geometry import _decode
    from bench.ring_threshold import cases, rd3
    from tests.test_ring_overlap import ROOT, compile_probe

    shutil.copytree(ROOT/"physics/src", tmp_path/"physics/src")
    if skip_equality:
        source = tmp_path/"physics/src/objective.rs"
        text = source.read_text()
        needle = "if norm < 1e-6 { return 0.0; }"
        assert text.count(needle) == 1
        source.write_text(text.replace(needle, needle.replace("<", "<=")))
    program = compile_probe(tmp_path)
    data = "".join(rd3([c], False, [c]) for c in cases())
    result = subprocess.run([program], input=data.encode("ascii"), capture_output=True,
                            check=True, timeout=10)
    assert not result.stderr
    rows = [_decode(row, 22) for row in result.stdout.splitlines()]
    assert len(rows) == 7
    for i, row in enumerate(rows):
        if i < (5 if skip_equality else 2):
            assert not any(row)
        else:
            assert abs(row[0]+1.5) < 2.**-40 and any(row[1:19]) and not any(row[19:])
