"""Release wiring and negative controls, independent of a real Rattle installation."""
from pathlib import Path

import pytest

from scripts import native_pair


def test_release_command_uses_the_pinned_label_and_ignores_external_bazel_settings(tmp_path):
    command = native_pair.build_command(tmp_path, distdir=None, diagnostic=None)
    assert command[0] == "bazel"
    assert command.index("--ignore_all_rc_files") < command.index("build")
    assert f"--output_base={tmp_path}" in command
    assert "--@rattle//bazel:rattle=@rattle//:bootstrapped" in command
    assert "--define=checked=off" in command
    assert "--@rules_rust//rust/toolchain/channel=nightly" in command
    assert "--symlink_prefix=/" in command
    assert "--incompatible_strict_action_env" in command
    assert "--sandbox_default_allow_network=false" in command


def test_probe_checks_never_follow_a_workspace_symlink(tmp_path, monkeypatch):
    actions = []
    monkeypatch.setattr(native_pair, "validate", lambda executable: actions.append(executable) or {})
    monkeypatch.setattr(native_pair.check_contact, "check", lambda path: actions.append(path))
    monkeypatch.setattr(native_pair.check_numeric, "check", lambda path: actions.append(path) or {})
    monkeypatch.setattr(native_pair.check_explicit_gradient, "validate", lambda path: actions.append(path) or {})
    monkeypatch.setattr(native_pair.check_narrow, "check", lambda path: actions.append(path) or {})
    monkeypatch.setattr(native_pair.cartesian_enumeration, "check", lambda path: actions.append(path) or [])
    monkeypatch.setattr(native_pair.angle_response, "check", lambda path: actions.append(path) or [])
    monkeypatch.setattr(native_pair.direction_witness, "check", lambda path: actions.append(path) or [])
    monkeypatch.setattr(native_pair.check_twist_projection, "validate", lambda path: actions.append(path) or {})
    monkeypatch.setattr(native_pair.strain_panel, "evaluate", lambda path: actions.append(path) or {})
    native_pair.check_programs(tmp_path, release=True)
    assert (tmp_path / "strain.json").is_file()
    assert (tmp_path / "direction-witness.json").is_file()
    assert (tmp_path / "angle-response.json").is_file()
    assert (tmp_path / "twist.json").is_file()
    assert (tmp_path / "cartesian.json").is_file()
    assert (tmp_path / "anchors.json").is_file()
    assert actions == [tmp_path / name for name in (
        "pair_probe", "contact_probe", "numeric_probe", "numeric_probe", "enum_probe",
        "enum_probe", "enum_probe", "enum_probe", "anchor_probe", "projection_probe")]
    assert (tmp_path / "numeric.json").is_file()
    assert (tmp_path / "integrated.json").is_file()
    assert (tmp_path / "explicit-gradient.json").is_file()


def test_release_stops_on_failed_integration_probe(tmp_path, monkeypatch):
    monkeypatch.setattr(native_pair, "validate", lambda executable: {})
    def fail(path):
        raise ValueError("contact failure")
    monkeypatch.setattr(native_pair.check_contact, "check", fail)
    with pytest.raises(ValueError, match="contact failure"):
        native_pair.check_programs(tmp_path, release=True)
    assert not (tmp_path / "integrated.json").exists()


def test_no_shared_binary_path_in_native_gates():
    for name in ("scripts/native_pair.py", "scripts/ci.sh"):
        assert "bazel-bin" not in (native_pair.ROOT / name).read_text()


def test_capture_only_the_process_exit_and_bytes_checked_together(tmp_path):
    from bench.run import digest

    log = tmp_path / "energy.log"
    log.write_text("error: `gaussian_pair` has goals that its tactic doesn't prove\n"
                   " --> gaussian/src/lib.rt:13:2\n"
                   " goal returns-clause-energy, line 5 : failed equation\n")
    record = native_pair.mutation_record("energy", 1, log)
    assert record == {"exit_code": 1, "sha256": digest(log)}
    for status in (0, False, True, 1.0, -9, 2):
        with pytest.raises(ValueError):
            native_pair.mutation_record("energy", status, log)
    with pytest.raises(ValueError):
        native_pair.mutation_record("derivative", 1, log)
    log.write_text("unrelated failure\n")
    with pytest.raises(ValueError):
        native_pair.mutation_record("energy", 1, log)

def test_changed_log_or_incomplete_mutation_list_cannot_publish(tmp_path, monkeypatch):
    from bench.run import digest

    monkeypatch.setattr(native_pair, "MUTANTS", {"energy": native_pair.MUTANTS["energy"]})
    log = tmp_path / "energy.log"
    log.write_text("error: `gaussian_pair` has goals that its tactic doesn't prove\n"
                   " --> gaussian/src/lib.rt:13:2\n"
                   " goal returns-clause-energy, line 5 : failed equation\n")
    rows = {"energy": native_pair.mutation_record("energy", 1, log)}
    expected = {"mutations": {"energy": digest(log)}, "exit_codes": {"energy": 1}}
    assert native_pair.mutation_summary(tmp_path, rows) == expected
    with pytest.raises(ValueError):
        native_pair.mutation_summary(tmp_path, {})
    log.write_text(log.read_text().replace("failed equation", "a different equation"))
    with pytest.raises(ValueError):
        native_pair.mutation_summary(tmp_path, rows)
