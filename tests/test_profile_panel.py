"""A changed numerical request or a changed result invalidates a CPU profile."""
from pathlib import Path

import pytest


def test_profile_binds_identity_and_replay_results(tmp_path):
    import json
    from bench.profile_panel import seal
    from bench.run import digest

    samples = tmp_path / "sampled"
    samples.mkdir()
    (samples / "cpu.bin").write_bytes(b"synthetic stream")
    (tmp_path / "comparison.json").write_text("{}")
    (tmp_path / "workload.json").write_text("{}")
    identity = samples / "records.json.identity.json"
    records = dict(binary="a"*64, pid=123)
    info = dict(schema="cpu-sample-identity-v1", pid=123, binary_sha256="a"*64,
                raw_sha256=digest(samples / "cpu.bin"))
    for change in (dict(pid=1), dict(binary_sha256="b"*64), dict(raw_sha256="c"*64)):
        identity.write_text(json.dumps({**info, **change}))
        with pytest.raises(ValueError):
            seal(tmp_path, records)
    identity.write_text(json.dumps(info))
    seal(tmp_path, records)
    evidence = json.loads((tmp_path / "recording.json").read_text())
    assert evidence["comparison"] == digest(tmp_path / "comparison.json")
    assert evidence["identity"] == digest(identity)
    assert evidence["workload"] == digest(tmp_path / "workload.json")


@pytest.mark.parametrize("name", ["request", "response", "sdf"])
def test_differential_replay_is_mandatory(tmp_path: Path, name):
    from bench.profile_panel import compare
    left = {"request": "a", "response": "b", "sdf": {"p.sdf": "c"}}
    assert compare(left, dict(left)) == left
    for x in (None, "changed"):
        with pytest.raises(ValueError):
            compare(left, {**left, name: x})
    for x in (None, "", {}):
        bad = {**left, name: x}
        with pytest.raises(ValueError):
            compare(bad, dict(bad))
