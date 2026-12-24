"""No daemon, network, real binaries or bootstrap. Emulate the isolated tar stream."""
from hashlib import sha256
from io import BytesIO
import json
import os
import subprocess
import tarfile

import pytest

from containers.toolchain import export, install

IMAGE = "sha256:" + "d"*64
PIN = sha256(b"checker").hexdigest()
FILES = (*export.COMPILERS, export.CHECKER)


def archive(data, *, extra=None, missing=None, link=None, damaged=None):
    stream = BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in [*data] + ([extra] if extra else []):
            if name == missing:
                continue
            entry = tarfile.TarInfo(name)
            entry.mode = 0o555 if name in FILES else 0o444
            body = data.get(name, b"extra") + (b"!" if name == damaged else b"")
            if link and link[0] == name:
                entry.type = link[1]
                entry.linkname = FILES[0]
                body = b""
            entry.size = len(body)
            tar.addfile(entry, BytesIO(body))
        end = tar.offset
    return stream.getvalue()[:end+1024]


@pytest.fixture
def fake(tmp_path, monkeypatch):
    root = tmp_path/"toolchain"
    (root/"rattle").mkdir(parents=True)
    monkeypatch.setattr(export, "RATTLE", sha256(b"compiler").hexdigest())
    source = dict(revision=export.REVISION, sha256=sorted(export.INVENTORIES)[0])
    inventory = {"LICENSE": "0"*64}
    notices = sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
    monkeypatch.setattr(export, "NOTICES", notices)
    crates = {"dummy/LICENSE": "f"*64}
    monkeypatch.setattr(install, "_CRATE_NOTICES", sha256(json.dumps(crates, sort_keys=True).encode()).hexdigest())
    origin = dict(source=dict(source), compiler=export.RATTLE, checker=PIN,
                  notices=notices, scope="internal-evaluation")
    calls = []

    def identity(path, *, toolchain):
        assert path == root and toolchain
        return source

    def receive(argv, **kw):
        calls.append(argv)
        assert kw["check"] and "--pull=never" in argv and "--read-only" in argv
        assert "--network=none" in argv and "--cap-drop=ALL" in argv
        assert "--security-opt=no-new-privileges" in argv and "--cpuset-cpus=3" in argv
        assert "65534:65534" in argv and not any(x in argv for x in ("--mount", "-v"))
        assert IMAGE in argv and "run" in argv
        assert "antt --version" in " ".join(argv)
        kw["stdout"].write(case["stream"])
        if case.get("exit"):
            raise subprocess.CalledProcessError(1, ["docker"])

    monkeypatch.setattr(install.os, "sched_getaffinity", lambda _: {3, 7}, raising=False)
    monkeypatch.setattr(install.native_identity, "identity", identity)
    monkeypatch.setattr(install.subprocess, "run", receive)
    case = dict(root=root, calls=calls, source=source, origin=origin)

    def invoke(*, pin=PIN, image=IMAGE, cpu=None, sums=None, other=None, suffix=b"", **change):
        data = {"origin.json": (json.dumps(origin, sort_keys=True)+"\n").encode(),
                **dict.fromkeys(export.COMPILERS, b"compiler"), export.CHECKER: b"checker"}
        book = {n: sha256(b).hexdigest() for n, b in data.items()}
        book["notices/upstream/LICENSE"] = inventory["LICENSE"]
        book["notices/antt-Cargo.lock"] = export.checker.LOCK
        book["notices/crates/dummy/LICENSE"] = "f"*64
        if other:
            book[other] = "d"*64
        raw = "".join(f"{book[n]}  {n}\n" for n in sorted(book)).encode()
        case["stream"] = archive({"SHA256SUMS": raw, **data}, **change)+suffix
        return install.install(root, image, sums or sha256(raw).hexdigest(), pin, cpu)

    case.update(run=invoke, build=root/"rattle/build")
    return case


def test_four_independent_files_with_external_pins_and_no_overwrite(fake):
    result = fake["run"]()
    assert result["image"] == IMAGE and result["cpu"] == 3 and result["checker"] == PIN
    assert result["source"] == result["producer"] == fake["source"]
    source = fake["root"]
    assert len({(source/n).stat().st_ino for n in FILES}) == 4
    assert all(os.access(source/n, os.X_OK) for n in FILES)
    assert {p for p in fake["build"].rglob("*") if p.is_file()} == {source/n for n in FILES}
    with pytest.raises(FileExistsError):
        fake["run"]()
    assert len(fake["calls"]) == 1


@pytest.mark.parametrize("kw", [
    {"image": "user:tag"}, {"sums": "not-a-pin"}, {"pin": "not-a-pin"}, {"cpu": 5},
    {"cpu": True}, {"cpu": -1},
])
def test_bad_arguments_never_start_docker(fake, kw):
    with pytest.raises(ValueError):
        fake["run"](**kw)
    assert not fake["calls"]


@pytest.mark.parametrize("kw", [
    {"extra": FILES[0]}, {"extra": "../stray"}, {"extra": "extra"}, {"missing": FILES[0]},
    {"missing": FILES[1]}, {"missing": FILES[2]}, {"missing": FILES[3]}, {"missing": "origin.json"},
    {"damaged": FILES[0]}, {"damaged": FILES[1]}, {"damaged": FILES[2]}, {"damaged": FILES[3]},
    {"link": (FILES[1], tarfile.SYMTYPE)}, {"link": (FILES[1], tarfile.LNKTYPE)},
    {"suffix": b"surprise"}, {"suffix": bytes(1024)}, {"sums": "f"*64}, {"pin": "a"*64},
    {"other": "notices/extra.sdf"}, {"other": "notices/crates/../LICENSE"},
    {"other": "rattle/build/another"}, {"other": "notices/upstream/NOTICE.new"},
    {"other": "notices/crates/fake/LICENSE.data"},
])
def test_missing_or_extra_members_and_wrong_pins_never_publish(fake, kw):
    with pytest.raises(ValueError):
        fake["run"](**kw)
    assert not fake["build"].exists()


@pytest.mark.parametrize("field", ["scope", "checker", "compiler", "notices", "extra", "source"])
def test_checksum_approval_alone_does_not_bind_origin(fake, field):
    fake["origin"][field] = {"revision": export.REVISION, "sha256": "1"*64} if field == "source" else "x"
    with pytest.raises(ValueError):
        fake["run"]()
    assert not fake["build"].exists()


@pytest.mark.parametrize("field", ["sha256", "revision"])
def test_unknown_receiver_inventory_or_revision(fake, field):
    fake["source"][field] = "b"*len(fake["source"][field])
    with pytest.raises(ValueError):
        fake["run"]()
    assert not fake["calls"]


@pytest.mark.parametrize("part", [".", "rattle", "rattle/build"])
def test_no_links_in_destination(fake, part):
    path = fake["root"]/part
    target = fake["root"].parent/"elsewhere"
    if path.exists():
        path.rename(target)
    path.symlink_to(target)
    with pytest.raises((ValueError, FileExistsError)):
        fake["run"]()
    assert not fake["calls"]


def test_full_tar_then_failed_container_remains_a_failure(fake):
    fake["exit"] = True
    with pytest.raises(subprocess.CalledProcessError):
        fake["run"]()
    assert not fake["build"].exists()
