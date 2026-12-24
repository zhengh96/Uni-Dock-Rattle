"""Small packaging controls using synthetic data, without Docker or Cargo."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import tarfile

import pytest

from containers.toolchain import checker, export


def archive(tmp_path, internal="dummy-1.0/lib.rs"):
    cache = tmp_path/"crates"
    cache.mkdir()
    path = cache/"dummy-1.0.crate"
    with tarfile.open(path, "w:gz") as tar:
        info = tarfile.TarInfo(internal)
        info.size = 3
        tar.addfile(info, BytesIO(b"abc"))
    return cache, dict(name="dummy", version="1.0", checksum=hashlib.sha256(path.read_bytes()).hexdigest())


def test_rebuild_only_uses_verified_crates(tmp_path):
    cache, package = archive(tmp_path)
    dest = tmp_path/"vendor"
    checker.vendor(cache, dest, [package])
    entry = dest/"dummy-1.0"
    assert (entry/"lib.rs").read_bytes() == b"abc"
    assert json.loads((entry/".cargo-checksum.json").read_bytes()) == dict(
        files={"lib.rs": hashlib.sha256(b"abc").hexdigest()}, package=package["checksum"])
    with pytest.raises(FileExistsError):
        checker.vendor(cache, dest, [package])


def test_mixed_or_escaping_crates_fail_before_use(tmp_path):
    cache, package = archive(tmp_path, "elsewhere/README")
    with pytest.raises(ValueError, match="checksum"):
        checker.vendor(cache, tmp_path/"bad", [dict(package, checksum="c"*64)])
    with pytest.raises(ValueError, match="member"):
        checker.vendor(cache, tmp_path/"path", [package])
    assert not (tmp_path/"path/elsewhere").exists()


def test_standalone_package_keeps_both_parent_modules_and_uses_a_fresh_home(tmp_path, monkeypatch):
    src, work = tmp_path/"src", tmp_path/"out"
    for name in ("antt/crates", "antt/kernels", "antt/tools/agda2antt",
                 "rattle/build/cargo/antt", "rattle/bootstrap/image/for-antt"):
        (src/name).mkdir(parents=True)
    for name in ("antt/Cargo.toml", "rattle/bootstrap/for-musl.sh"):
        (src/name).touch()
    for name, pin in (("antt/Cargo.lock", "LOCK"), ("rattle/build/cargo/antt/Cargo.lock", "PATCHED")):
        (src/name).write_text("package = []")
        monkeypatch.setattr(checker, pin, hashlib.sha256((src/name).read_bytes()).hexdigest())
    image = src/"rattle/bootstrap/image"
    modules = ("allocator.rs", "memory.rs")
    for name in modules:
        (image/name).write_text(name)
    (image/"for-antt/lib.rs").touch()
    monkeypatch.setattr(checker.subprocess, "check_output", lambda *a, **kw: "commit-hash: "+checker.RUSTC)

    class InspectedInputs(Exception):
        pass

    def inspect_build(argv, *, env, cwd, check):
        assert argv[:3] == ["cargo", "build", "--frozen"] and check
        assert cwd == work/"antt" and env["CARGO_NET_OFFLINE"] == "true"
        assert Path(env["CARGO_HOME"]).parent == work
        assert f"--remap-path-prefix={work}=/build" in env["RUSTFLAGS"]
        for name in modules:
            assert (work/"allocator"/".."/name).read_text() == name
        # Stop before invoking a compiler or producing a binary.
        raise InspectedInputs

    monkeypatch.setattr(checker.subprocess, "run", inspect_build)
    with pytest.raises(InspectedInputs):
        checker.build(src, tmp_path/"unused", work)


def test_every_bootstrap_file_must_exist_and_match_the_independent_pin(tmp_path):
    compiler = b"compiler"
    pin = hashlib.sha256(compiler).hexdigest()
    for name in export.COMPILERS:
        file = tmp_path/name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(compiler)
        file.chmod(0o755)
    export.check_stages(tmp_path, pin)
    with pytest.raises(ValueError, match="pin"):
        export.check_stages(tmp_path, "d"*64)
    last = tmp_path/export.COMPILERS[-1]
    last.write_bytes(b"changed")
    with pytest.raises(ValueError):
        export.check_stages(tmp_path, pin)
    for link in (os.symlink, os.link):
        last.unlink()
        link(tmp_path/export.COMPILERS[0], last)
        with pytest.raises(ValueError):
            export.check_stages(tmp_path, pin)


@pytest.mark.parametrize("marker", [b"/home/local/file.rs", b"/root/.cargo/x", b"/Users/name/p",
                                    b"/scratch/job/9", b"/custom/build/work/out"])
def test_approved_digest_does_not_excuse_embedded_paths(marker):
    with pytest.raises(ValueError, match="path"):
        export.screen(b"ELF\x00"+marker, [Path("/custom/build/work")])


def test_synthetic_empty_notice_archive_is_not_the_official_inventory(tmp_path):
    path = tmp_path/"notices.tar"
    with tarfile.open(path, "w"):
        pass
    with pytest.raises(ValueError, match="notice"):
        export.notices(path)


def test_dynamic_loader_or_dependency_cannot_enter_the_artifact(tmp_path):
    file = tmp_path/"bad"
    file.write_bytes(b"dummy")
    file.chmod(0o755)
    with pytest.raises(ValueError, match="ELF"):
        export.binary(file, hashlib.sha256(b"dummy").hexdigest(), [])
    with pytest.raises(ValueError, match="digest"):
        export.binary(file, "0"*64, [])


@pytest.mark.parametrize("tag", [b"INTERP", b"(NEEDED)", b"(RPATH)", b"(RUNPATH)"])
def test_runtime_dependency_metadata_rejected(monkeypatch, tmp_path, tag):
    synthetic = b"\x7fELF\x02\x01" + bytes(12) + b"\x3e\x00"
    file = tmp_path/"elf"
    file.write_bytes(synthetic)
    file.chmod(0o755)
    monkeypatch.setattr(export.subprocess, "check_output", lambda *a, **kw: tag)
    with pytest.raises(ValueError, match="runtime"):
        export.binary(file, hashlib.sha256(synthetic).hexdigest(), [])


def test_an_approved_compiler_cannot_stand_in_for_the_separate_checker(tmp_path):
    with pytest.raises(ValueError, match="checker"):
        export.export(tmp_path, tmp_path, tmp_path, tmp_path, export.RATTLE, tmp_path)


def test_packaging_context_has_no_builder_commands_or_implicit_copies():
    file = Path(__file__).resolve().parents[1]/"containers/toolchain/Dockerfile"
    lines = [line.strip() for line in file.read_text().splitlines() if line and not line.startswith("#")]
    assert [s for s in lines if s.startswith(("RUN ", "COPY ", "ADD "))] == ["ADD payload.tar /opt/toolchain/"]
    assert "USER 65534:65534" in lines
