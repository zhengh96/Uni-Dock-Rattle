"""The source pin must be supplied independently of the files being checked."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

from scripts.native_identity import identity


REV = "1a" * 20
ROOT = Path(__file__).resolve().parents[1]
FILES = ("gaussian/src/lib.rt", "gaussian/specs/Lib.antt", "gaussian/proofs/Lib.antt",
         "gaussian/BUILD.bazel", "scripts/stage.py", "rattle/compiler/backend/build/BUILD.bazel")


def sources(root):
    for name in FILES:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name + "\n")
        path.chmod(0o644)
    (root / "scripts/stage.py").chmod(0o755)
    (root / "link").symlink_to("scripts/stage.py")


def pin(role, revision, tree):
    return hashlib.sha256(b"native-source-v1\0" + role.encode() + b"\0" +
                          revision.encode() + b"\0" + tree).hexdigest()


@pytest.fixture
def exported(tmp_path, monkeypatch):
    # Independently construct the same NUL-separated records as git ls-tree -rz.
    sources(tmp_path)
    (tmp_path / ".revision").write_text(REV + "\n")
    records = []
    for name in sorted((*FILES, "link")):
        content = b"scripts/stage.py" if name == "link" else (name + "\n").encode()
        mode = {"link": "120000", "scripts/stage.py": "100755"}.get(name, "100644")
        blob = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
        records.append(f"{mode} blob {blob}\t{name}\0".encode())
    tree = b"".join(records)
    monkeypatch.setenv("UNIDOCK_SOURCE_SHA256", pin("project", REV, tree))
    monkeypatch.setenv("RATTLE_SOURCE_SHA256", pin("toolchain", REV, tree))
    return tmp_path


@pytest.mark.parametrize("toolchain", [False, True])
def test_archive_pin_is_external_and_role_specific(exported, monkeypatch, toolchain):
    key = "RATTLE_SOURCE_SHA256" if toolchain else "UNIDOCK_SOURCE_SHA256"
    expected = os.environ[key]
    assert identity(exported, toolchain=toolchain) == {"revision": REV, "sha256": expected}
    monkeypatch.delenv(key)
    with pytest.raises(ValueError, match=key):
        identity(exported, toolchain=toolchain)
    monkeypatch.setenv(key, "f" * 64)
    with pytest.raises(ValueError):
        identity(exported, toolchain=toolchain)


@pytest.mark.parametrize("name", (*FILES, ".revision", "gaussian/src/injected.rs",
                                  "ud2/__pycache__/extra.py", "extra/.gitignore"))
def test_changed_or_added_files_cannot_keep_the_same_revision(exported, name):
    path = exported / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("b" * 40)
    with pytest.raises(ValueError):
        identity(exported, toolchain=True)


@pytest.mark.parametrize("change", ["deleted", "mode", "link", "file_as_link"])
def test_archive_tracks_file_kind_targets_and_mode(exported, change):
    path = exported / "scripts/stage.py"
    if change == "deleted":
        path.unlink()
    elif change == "mode":
        path.chmod(0o644)
    elif change == "link":
        (exported / "link").unlink()
        (exported / "link").symlink_to("gaussian/src/lib.rt")
    else:
        path.unlink()
        path.symlink_to("../gaussian/src/lib.rt")
    with pytest.raises(ValueError):
        identity(exported, toolchain=False)


@pytest.mark.parametrize("toolchain,cache", [(False, "build/native/actions.json"),
                                            (False, "ud2/__pycache__/runner.cpython-312.pyc"),
                                            (True, "rattle/build/stage4/rattle"),
                                            (True, "antt/target/release/antt")])
def test_normal_build_outputs_do_not_change_identity(exported, toolchain, cache):
    original = identity(exported, toolchain=toolchain)
    (exported / cache).parent.mkdir(parents=True, exist_ok=True)
    (exported / cache).write_bytes(b"generated")
    assert identity(exported, toolchain=toolchain) == original


def commit(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args])

    git("init", "-q")
    (root / ".gitignore").write_text("*.ignored\n")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "source")
    return git


def test_clean_git_and_real_export_agree_without_trusting_the_index(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    monkeypatch.delenv("UNIDOCK_SOURCE_SHA256", raising=False)
    sources(root)
    git = commit(root)
    rev = git("rev-parse", "HEAD").decode().strip()
    expected = pin("project", rev, git("ls-tree", "-rz", "--full-tree", rev))
    assert subprocess.check_output([sys.executable, "-I", "-B", ROOT / "scripts/native_identity.py",
                                    "--git-pin", root], text=True).strip() == expected
    assert identity(root, toolchain=False) == {"revision": rev, "sha256": expected}
    copy = tmp_path / "export"
    copy.mkdir()
    subprocess.run(["tar", "-xf", "-", "-C", copy], input=git("archive", "HEAD"), check=True)
    (copy / ".revision").write_text(rev)
    monkeypatch.setenv("UNIDOCK_SOURCE_SHA256", expected)
    assert identity(copy, toolchain=False) == identity(root, toolchain=False)
    (root / "extra.ignored").write_text("untracked")
    with pytest.raises(ValueError):
        identity(root, toolchain=False)
    (root / "extra.ignored").unlink()
    git("update-index", "--assume-unchanged", "gaussian/src/lib.rt")
    (root / "gaussian/src/lib.rt").write_text("changed")
    with pytest.raises(ValueError):
        identity(root, toolchain=False)


def test_git_projection_checks_full_checkout_and_exact_deployed_toolchain(tmp_path, monkeypatch):
    root, copy = tmp_path / "repo", tmp_path / "deployed"
    kept = ["LICENSE", "NOTICE", "antt/src/lib.rs", "antt/third_party/mathlib/NOTICE",
            "rattle/compiler/backend/build/BUILD.bazel", "rattle/MODULE.bazel.lock", "x86-model/README"]
    for name in kept + ["README.md", "skills/rattle/SKILL.md", "antt/mathlib/grh/omitted.antt"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    git = commit(root)
    rev = git("rev-parse", "HEAD").decode().strip()
    projected = pin("toolchain", rev, git("ls-tree", "-rz", "--full-tree", rev, "--", *kept))
    command = [sys.executable, "-I", "-B", ROOT / "scripts/native_identity.py",
               "--git-pin", "--deployed-toolchain", root]
    assert subprocess.check_output(command, text=True).strip() == projected
    monkeypatch.setenv("RATTLE_SOURCE_SHA256", projected)
    assert identity(root, toolchain=True)["sha256"] == pin(
        "toolchain", rev, git("ls-tree", "-rz", "--full-tree", rev))
    copy.mkdir()
    archive = git("archive", "HEAD", "LICENSE", "NOTICE", "antt", "rattle", "x86-model",
                  ":(exclude)antt/mathlib")
    subprocess.run(["tar", "-xf", "-", "-C", copy], input=archive, check=True)
    (copy / ".revision").write_text(rev)
    assert identity(copy, toolchain=True)["sha256"] == projected
    for directory in (root, copy):
        (directory / "README.md").write_text("changed")
        with pytest.raises(ValueError):
            identity(directory, toolchain=True)


def compilers(root):
    paths = [root / "rattle/build" / name for name in ("rattle", "stage4/rattle", "stage5/rattle")]
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"bootstrap fixture")
        path.chmod(0o755)
    return paths


def test_bootstrap_preflight_does_not_accept_an_orphaned_compiler(exported, tmp_path_factory):
    # Copy the launcher so its fixed revision can point at the synthetic archive.
    driver = tmp_path_factory.mktemp("bootstrap-driver")
    (driver / "scripts").mkdir()
    for name in ("bootstrap.sh", "native_identity.py"):
        shutil.copy2(ROOT / "scripts" / name, driver / "scripts" / name)
    (driver / "versions.env").write_text(f"RATTLE_REV={REV}\n")
    env = dict(os.environ, RATTLE_ROOT=str(exported),
               PATH=f"{Path(sys.executable).parent}:{os.environ['PATH']}")
    cached, stage4, stage5 = compilers(exported)
    stage4.unlink()
    command = ["bash", driver / "scripts/bootstrap.sh"]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    assert result.returncode and "stage4" in result.stderr
    assert not stage4.exists() and cached.read_bytes() == stage5.read_bytes()
    compilers(exported)
    good = subprocess.run(command, env=env, capture_output=True, text=True, check=True)
    assert hashlib.sha256(cached.read_bytes()).hexdigest() in good.stdout
    del env["RATTLE_SOURCE_SHA256"]
    assert subprocess.run(command, env=env, capture_output=True).returncode != 0


@pytest.mark.parametrize("change", ["missing", "wrong", "installed", "empty", "link", "nonexec"])
def test_bootstrap_uses_three_real_matching_executables(tmp_path, change):
    from scripts.native_identity import verify_bootstrap

    cached, stage4, stage5 = compilers(tmp_path)
    assert verify_bootstrap(tmp_path) == hashlib.sha256(cached.read_bytes()).hexdigest()
    if change == "missing":
        stage5.unlink()
    elif change == "wrong":
        stage4.write_bytes(b"different compiler")
    elif change == "installed":
        cached.write_bytes(b"substituted")
    elif change == "empty":
        for path in (cached, stage4, stage5):
            path.write_bytes(b"")
    elif change == "link":
        stage4.unlink()
        stage4.symlink_to(stage5)
    else:
        cached.chmod(0o644)
    with pytest.raises(ValueError):
        verify_bootstrap(tmp_path)



def released(root, monkeypatch):
    # 仿照发布树：.revision 由 export-subst 写入提交号，部分文件 export-ignore
    sources(root)
    (root / ".revision").write_text("$Format:%H$\n")
    (root / "private.md").write_text("not exported\n")
    (root / ".gitattributes").write_text(".revision export-subst\n/private.md export-ignore\n")
    git = commit(root)
    rev = git("rev-parse", "HEAD").decode().strip()
    copy = root.parent / "export"
    copy.mkdir()
    subprocess.run(["tar", "-xf", "-", "-C", copy], input=git("archive", rev), check=True)
    monkeypatch.delenv("UNIDOCK_SOURCE_SHA256", raising=False)
    return git, rev, copy


def git_pin(root, *flags):
    return subprocess.check_output([sys.executable, "-I", "-B", ROOT / "scripts/native_identity.py",
                                    "--git-pin", *flags, root], text=True).strip()


def test_git_archive_pin_covers_exactly_the_exported_records(tmp_path, monkeypatch):
    git, rev, copy = released(tmp_path / "repo", monkeypatch)
    assert (copy / ".revision").read_text() == rev + "\n" and not (copy / "private.md").exists()
    rows = [row + b"\0" for row in git("ls-tree", "-rz", "--full-tree", rev).split(b"\0")
            if row and row.split(b"\t", 1)[1] not in (b".revision", b"private.md")]
    archived = pin("project", rev, b"".join(rows))
    assert git_pin(tmp_path / "repo", "--archive") == archived
    with pytest.raises(ValueError, match="UNIDOCK_SOURCE_SHA256"):
        identity(copy, toolchain=False)
    monkeypatch.setenv("UNIDOCK_SOURCE_SHA256", archived)
    assert identity(copy, toolchain=False) == {"revision": rev, "sha256": archived}
    # 检出目录同样接受这个导出摘要，但仍逐个核对检出的全部文件
    assert identity(tmp_path / "repo", toolchain=False)["revision"] == rev
    monkeypatch.setenv("UNIDOCK_SOURCE_SHA256", git_pin(tmp_path / "repo"))
    with pytest.raises(ValueError):
        identity(copy, toolchain=False)
    monkeypatch.setenv("UNIDOCK_SOURCE_SHA256", archived)
    (copy / "gaussian/src/lib.rt").write_text("changed")
    with pytest.raises(ValueError):
        identity(copy, toolchain=False)


@pytest.mark.parametrize("marker", ["2b" * 20 + "\n", "$Format:%H$\n"])
def test_export_marker_must_be_the_expanded_pinned_commit(tmp_path, monkeypatch, marker):
    git, rev, copy = released(tmp_path / "repo", monkeypatch)
    monkeypatch.setenv("UNIDOCK_SOURCE_SHA256", git_pin(tmp_path / "repo", "--archive"))
    (copy / ".revision").write_text(marker)
    with pytest.raises(ValueError):
        identity(copy, toolchain=False)


@pytest.mark.parametrize("marker", ["$Format:%H$\n", "2b" * 20 + "\n"])
def test_checkout_identity_comes_from_head_not_the_marker(tmp_path, monkeypatch, marker):
    # 旧快照可能跟踪已展开的 .revision。检出身份仍取自 HEAD。
    root = tmp_path / "repo"
    monkeypatch.delenv("UNIDOCK_SOURCE_SHA256", raising=False)
    sources(root)
    (root / ".revision").write_text(marker)
    git = commit(root)
    rev = git("rev-parse", "HEAD").decode().strip()
    assert identity(root, toolchain=False) == {"revision": rev, "sha256": git_pin(root)}
    (root / ".revision").write_text("3c" * 20 + "\n")
    with pytest.raises(ValueError):
        identity(root, toolchain=False)


def test_repository_marks_its_own_archives():
    attributes = (ROOT / ".gitattributes").read_text().splitlines()
    assert "/.revision export-subst" in attributes and "/.revision -export-ignore" in attributes
    marker = ROOT / ".revision"
    assert not marker.is_symlink()
    if (ROOT / ".git").exists():
        # 新仓库的首次提交前也要检查已暂存的字节。
        assert marker.read_bytes() == b"$Format:%H$\n"
        assert subprocess.check_output(["git", "-C", ROOT, "show", ":.revision"]) == marker.read_bytes()
    else:
        assert re.fullmatch(rb"[0-9a-f]{40}\n", marker.read_bytes())


def test_empty_pin_variable_counts_as_absent(tmp_path, monkeypatch):
    # Docker 未传的构建参数是空字符串，检出目录不能因此失败，导出树不能因此通过
    git, rev, copy = released(tmp_path / "repo", monkeypatch)
    monkeypatch.setenv("UNIDOCK_SOURCE_SHA256", "")
    assert identity(tmp_path / "repo", toolchain=False)["revision"] == rev
    with pytest.raises(ValueError, match="UNIDOCK_SOURCE_SHA256"):
        identity(copy, toolchain=False)
