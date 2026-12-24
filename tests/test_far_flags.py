"""UDR-FARFLAGS01. Small RD3 development checks. No docking or timing."""
import json
import subprocess

import pytest

from bench import far_flags


@pytest.fixture(scope="module")
def binary(tmp_path_factory):
    return far_flags.build(tmp_path_factory.mktemp("far-flags") / "trial")


def test_signed_zeros_flags_and_breakpoints(binary):
    subprocess.run([binary, "controls"], check=True, timeout=20)


def field(binary, receptor, ligand="1 0 0 0 0  0 0 0 6 0.25 2 0 1", angular=1):
    rd3 = f"RD3 -4 -4 -4 4 4 4 {angular} {receptor} 1 {ligand} 0 0 0"
    run = subprocess.run([binary, "charged"], input=rd3, text=True, stdout=subprocess.PIPE,
                         check=True, timeout=20)
    return json.loads(run.stdout)


def test_cutoff_and_two_ramps(binary):
    # Carbon radii sum to 3.8. One near, one on the last knot, one
    # aromatic beyond it, and one exactly on the excluded 8 A boundary.
    rows = "4 0 0 0 0  " + " ".join(f"{x} 0 0 6 -0.5 2 0 1" for x in (5.2, 5.3, 7, 8))
    assert field(binary, rows) == dict(hits=3, skipped=2, hydro_saved=2, angles=0, attachments=0)


def test_no_benefit_and_active_direction(binary):
    dense = "6 0 0 0 0  " + " ".join(f"{x} 0 0 6 0 2 0 0" for x in (-3, -2, -1, 1, 2, 3))
    assert field(binary, dense) == dict(hits=6, skipped=0, hydro_saved=0, angles=0, attachments=0)
    acceptors = "2 0 0 0 0  1.75 1 0 8 0 10 0 0   6 0 0 8 0 10 0 0"
    donor = "2 1 0 0 0   0 0 0 7 0 5 0 0   1 0 0 1 0 0 0 0  0 1"
    for enabled in (0, 1):
        assert field(binary, acceptors, donor, enabled) == dict(
            hits=2, skipped=1, hydro_saved=0, angles=enabled, attachments=enabled)


def test_panel_refuses_other_packets(tmp_path):
    for name in far_flags.REQUESTS:
        path = tmp_path / name / "plain"
        path.mkdir(parents=True)
        (path / "request").write_bytes(b"DOCK3\nRD3")
    with pytest.raises(ValueError, match="request"):
        far_flags.panel(tmp_path, tmp_path / "unused")
