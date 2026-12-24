"""Exposed synthetic controls for the fixed-geometry timing driver."""
import copy
from pathlib import Path
import subprocess

import pytest

from bench import far_trial as trial


@pytest.fixture(scope="module")
def program(tmp_path_factory):
    return trial.build(tmp_path_factory.mktemp("probe") / "build")


def carbons(xs):
    atoms = " ".join(f"{x} 0 0 6 -0.5 2 0 1" for x in xs)
    return (f"RD3 -4 -4 -4 4 4 4 1 {len(xs)} 0 0 0 0 {atoms} 1 "
            "1 0 0 0 0 0 0 0 6 0.25 2 0 1 0 0 0").encode()


def test_work_and_rejections(program):
    subprocess.run([program, "controls"], check=True, timeout=10)
    dense = trial.audit(program, carbons([-3, -2, -1, 1, 2, 3]), charged=True)
    assert trial.validate(dense)["skipped"] == 0
    result = trial.audit(program, carbons([5.2, 5.3, 7, 8]), charged=True)
    work = trial.validate(result)
    assert (work["hits"], work["skipped"], work["hydro_saved"]) == (3, 2, 2)
    for name in ("pairs", "steps", "gradient"):
        bad = copy.deepcopy(result)
        rows = bad["B"][name]
        if name == "pairs":
            rows.reverse()
        elif name == "steps":
            rows[0].pop()
        else:
            rows[0][1] ^= 1
        with pytest.raises(ValueError):
            trial.validate(bad)


def test_pins_and_discard_pattern(tmp_path):
    src = (trial.ROOT / "physics/src/objective.rs").read_bytes()
    generated = trial.projected(src)
    assert generated.startswith(src.decode())
    assert "(_, _, gx), (_, _, gy), (_, _, gz)" in generated
    with pytest.raises(ValueError):
        trial.projected(src.replace(b"sx.2", b"sx.1"))
    for name in trial.REQUESTS:
        folder = tmp_path/name/"plain"
        folder.mkdir(parents=True)
        (folder/"request").write_bytes(b"DOCK3\nRD3")
    with pytest.raises(ValueError, match="request"):
        trial.packet(tmp_path, name)


def test_fixed_blocks_and_timing_guards():
    ids = list(trial.REQUESTS)
    assert list(trial.schedule())[:4] == [(0, name, "AB") for name in ids] + [(1, ids[1], "BA")]
    records = [dict(block=i, name=name, order=order, A=[100, 110], B=[95, 101],
                    calls=1024) for i, name, order in trial.schedule()]
    assert trial.summary(records)["advance"]
    changed = copy.deepcopy(records)
    for record in changed:
        if record["name"] == ids[1]:
            record["B"][0] = 102
    assert not trial.summary(changed)["advance"]
    for bad in [records[:-1], records[::-1],
                [*records[:-1], dict(records[-1], A=[0, 1])],
                [*records[:-1], dict(records[-1], calls=1023)]]:
        with pytest.raises(ValueError):
            trial.summary(bad)
