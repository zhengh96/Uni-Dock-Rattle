"""Exercise the real gate up to pytest or the first proof driver."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


def executable(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\nset -eu\n" + body + "\n")
    path.chmod(0o700)


def gate_run(tmp_path, gate, compiler=None, *, join_status=0):
    project = tmp_path / "engine"
    (project / "scripts").mkdir(parents=True)
    for name in ("scripts/ci.sh", "versions.env"):
        shutil.copy2(ROOT / name, project / name)
    toolchain = tmp_path / "toolchain"
    executable(toolchain / "rattle/build/rattle", "exit 99")
    executable(toolchain / "rattle/build/cargo/release/antt", "exit 99")
    versions = dict(line.split("=", 1) for line in (project / "versions.env").read_text().splitlines())
    (toolchain / ".revision").write_text(versions["RATTLE_REV"] + "\n")
    (tmp_path / "upstream").mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("bash", "cat", "dirname", "mkdir", "mktemp", "realpath", "rm"):
        (tools / name).symlink_to(shutil.which(name))
    # Stop at each expensive entry. Inherit no rustc from the host PATH.
    executable(tools / "python3", """
case "$*" in
    '-B -m scripts.gradient_binding --check') echo gradient >> checks; exit 0 ;;
    '-B -m scripts.closed_filter_join') echo join >> checks; exit "$JOIN_STATUS" ;;
    '-c '*) echo "$PATH" ;;
    '-m pytest '*) printf '%s\\n' "$@" > pytest.started; exit 42 ;;
    'tests/gaussian_operators/check.py') exit 43 ;;
    *) exit 99 ;;
esac""")
    if compiler is not None:
        executable(tools / "rustc", 'printf "%s\\n" "$@" > rustc.args\n' + compiler)
    env = dict(os.environ, PATH=str(tools), HOST_PATH=os.environ["PATH"], JOIN_STATUS=str(join_status),
               RATTLE_ROOT=str(toolchain), ORIGINAL=str(tmp_path / "upstream"))
    return subprocess.run([project / "scripts/ci.sh", gate], env=env, cwd=project,
                          capture_output=True, text=True, timeout=30)


@pytest.mark.parametrize("gate", ["development", "proofs", "rattle"])
def test_join_failure_stops_before_compiler_or_suite(tmp_path, gate):
    result = gate_run(tmp_path, gate, "exit 37", join_status=36)
    assert result.returncode == 36, result.stderr
    project = tmp_path / "engine"
    assert (project / "checks").read_text().splitlines() == ["gradient", "join"]
    assert not (project / "rustc.args").exists()
    assert not (project / "pytest.started").exists()


@pytest.mark.parametrize("gate", ["development", "rattle"])
def test_missing_rustc_stops_before_pytest(tmp_path, gate):
    result = gate_run(tmp_path, gate)
    assert result.returncode == 127, result.stderr
    assert not (tmp_path / "engine/pytest.started").exists()
    assert all(word in result.stderr for word in ("rustc", "PATH", "pytest"))


@pytest.mark.parametrize("gate", ["development", "rattle"])
def test_link_failure_keeps_original_error_and_status(tmp_path, gate):
    result = gate_run(tmp_path, gate, """
if [[ $1 == --version ]]; then exit 0; fi
echo 'fixture: cannot find crt1.o' >&2
exit 37""")
    assert result.returncode == 37, result.stderr
    assert not (tmp_path / "engine/pytest.started").exists()
    assert "fixture: cannot find crt1.o" in result.stderr
    assert all(word in result.stderr for word in ("rustc", "linker", "pytest"))


def test_zero_status_without_link_output_is_insufficient(tmp_path):
    result = gate_run(tmp_path, "rattle", "exit 0")
    assert result.returncode not in (0, 42)
    assert not (tmp_path / "engine/pytest.started").exists()
    assert "rustc" in result.stderr


@pytest.mark.parametrize("gate", ["development", "rattle"])
def test_real_host_link_reaches_pytest_without_staging_an_executable(tmp_path, gate):
    result = gate_run(tmp_path, gate, 'export PATH="$HOST_PATH"\nexec rustc "$@"')
    assert result.returncode == 42, result.stderr
    project = tmp_path / "engine"
    assert (project / "pytest.started").is_file()
    args = (project / "rustc.args").read_text().splitlines()
    assert "--edition=2024" in args and "-o" in args
    probe = Path(args[args.index("-o") + 1])
    assert probe.parent.parent == project / "build"
    assert not probe.exists()


def test_proof_driver_does_not_need_the_test_compiler(tmp_path):
    result = gate_run(tmp_path, "proofs", "exit 37")
    assert result.returncode == 43, result.stderr
    assert not (tmp_path / "engine/rustc.args").exists()
    assert not (tmp_path / "engine/pytest.started").exists()


def test_development_runner_keeps_pytest_scratch_outside_uploads(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    result = gate_run(tmp_path, "development", 'export PATH="$HOST_PATH"\necho probe > "$3"\nchmod 700 "$3"')
    assert result.returncode == 42, result.stderr
    project = tmp_path / "engine"
    args = (project / "pytest.started").read_text().splitlines()
    assert args[:3] == ["-m", "pytest", "-q"]
    option, = [arg for arg in args if arg.startswith("--basetemp=")]
    base = Path(option.split("=", 1)[1])
    assert base.is_absolute() and base.parent.parent == tmp_path
    assert not base.is_relative_to(project) and not base.exists()
    assert base.parent.is_dir() and base.parent.stat().st_mode & 0o777 == 0o700
    report, = [arg for arg in args if arg.startswith("--junitxml=")]
    assert Path(report.split("=", 1)[1]).parent.parent == project / "build"
