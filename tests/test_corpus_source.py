"""The corpus archive comes from the user; the code names no default download host."""
import subprocess
import sys
from pathlib import Path

import pytest

from bench import corpus


ROOT = Path(__file__).resolve().parents[1]


def test_no_default_download_location():
    assert not hasattr(corpus, "URL")
    # 主机名模式由 scripts/public_check.sh 在整棵导出树上检查


def run(*args, env=None):
    return subprocess.run([sys.executable, "-B", "-m", "bench.corpus", *args], cwd=ROOT,
                          capture_output=True, text=True, env=env)


def test_missing_source_is_a_clear_error(tmp_path):
    result = run(env={"PATH": "/usr/bin:/bin"})
    assert result.returncode != 0
    assert "UDR_CORPUS_ARCHIVE" in result.stderr and "SHA-256" in result.stderr


@pytest.mark.parametrize("via", ["argument", "environment"])
def test_supplied_archive_is_checked_against_the_pin(tmp_path, via):
    fake = tmp_path / "udbench.zip"
    fake.write_bytes(b"not the pinned archive")
    env = {"PATH": "/usr/bin:/bin"}
    args = (str(fake),) if via == "argument" else ()
    if via == "environment":
        env["UDR_CORPUS_ARCHIVE"] = str(fake)
    result = run(*args, env=env)
    assert result.returncode != 0 and "unexpected benchmark archive hash" in result.stderr


def test_resolve_prefers_argument_then_environment(tmp_path, monkeypatch):
    monkeypatch.delenv("UDR_CORPUS_ARCHIVE", raising=False)
    with pytest.raises(SystemExit):
        corpus.source(None)
    monkeypatch.setenv("UDR_CORPUS_ARCHIVE", str(tmp_path / "env.zip"))
    assert corpus.source(None) == tmp_path / "env.zip"
    assert corpus.source(tmp_path / "arg.zip") == tmp_path / "arg.zip"
