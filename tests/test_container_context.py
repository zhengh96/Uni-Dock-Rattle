"""Isolated package and wheel fixtures. No installation, execution or image build."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import stat
from zipfile import ZipFile

import pytest

from scripts import container_context as context, firstcold_wheels as wheels, stage
from scripts.preview_consumer_4dd4 import RUNTIME, encode
from tests.test_coverage_samples import fixture as inert_elf


def wheel(name, version, requires):
    info = f"{name}-{version}.dist-info/"
    tags = "cp312-cp312-manylinux_2_28_x86_64"
    metadata = f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n"
    metadata += "".join(f"Requires-Dist: {req}\n" for req in requires)
    raw = BytesIO()
    with ZipFile(raw, "w") as archive:
        rows = []
        for entry, body in (("METADATA", metadata), ("WHEEL", f"Wheel-Version: 1.0\nTag: {tags}\n")):
            archive.writestr(info+entry, body)
            pin = urlsafe_b64encode(sha256(body.encode()).digest()).decode().rstrip("=")
            rows.append(f"{info}{entry},sha256={pin},{len(body)}\n")
        archive.writestr(info+"RECORD", "".join(rows)+info+"RECORD,,\n")
    return raw.getvalue()


def seal(package, **changes):
    hashes = {p.relative_to(package).as_posix(): stage.sha(p)
              for p in package.rglob("*") if p.is_file() and p.name != "manifest.json"}
    raw = encode({**dict(build="rattle", sha256=hashes), **changes})
    (package/"manifest.json").write_bytes(raw)
    return sha256(raw).hexdigest()


def inputs(tmp_path, monkeypatch, requires=("numpy", "pillow")):
    package = tmp_path/"approved"
    inert_elf(tmp_path)
    for name in stage.MODULES | set(stage.RIGHTS) | {"pipeline.py", "bin/ud2", "libexec/dock",
                                                     "requirements.txt", "versions.env"}:
        path = package/name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name == "libexec/dock":
            path.write_bytes((tmp_path/"dock").read_bytes())
        elif name == "requirements.txt":
            path.write_bytes(Path("requirements.txt").read_bytes())
        else:
            path.write_bytes(b"# inert\n")
        path.chmod(0o700 if name in ("libexec/dock", "bin/ud2") else 0o600)
    wheelhouse = tmp_path/"snapshot/wheelhouse"
    wheelhouse.mkdir(parents=True)
    (tmp_path/"snapshot/log").mkdir()
    lines = []
    for name, version in {**RUNTIME, **{f"aux{i}": "1" for i in range(8)}}.items():
        filename = f"{name}-{version}-cp312-cp312-manylinux_2_28_x86_64.whl"
        raw = wheel(name, version, requires if name == "rdkit" else ())
        (wheelhouse/filename).write_bytes(raw)
        lines.append(f"{sha256(raw).hexdigest()}  wheelhouse/{filename}\n")
    index = (tmp_path/"snapshot/log/dependencies.sha256")
    index.write_text("".join(sorted(lines)))
    monkeypatch.setattr(wheels, "DEPENDENCIES", stage.sha(index))
    return dict(package=package, wheelhouse=wheelhouse, dest=tmp_path/"export",
                manifest_sha256=seal(package), wheel_manifest_sha256=stage.sha(index))


def test_closed_context_and_hash_lock(tmp_path, monkeypatch, capsys):
    args = inputs(tmp_path, monkeypatch)
    dest = args["dest"]
    old = os.umask(0o077)
    try:
        context.main([str(args[k]) for k in ("package", "wheelhouse", "dest")]
                     + ["--manifest-sha256", args["manifest_sha256"],
                        "--wheel-manifest-sha256", args["wheel_manifest_sha256"]])
    finally:
        os.umask(old)
    assert capsys.readouterr().out.strip() == stage.sha(dest/"SHA256SUMS")
    expected = {}
    for path in args["package"].rglob("*"):
        if path.is_file():
            expected["package/"+str(path.relative_to(args["package"]))] = stage.sha(path)
    lock = []
    for name, version in sorted(RUNTIME.items()):
        path, = args["wheelhouse"].glob(name+"-*.whl")
        expected["wheelhouse/"+path.name] = stage.sha(path)
        lock.append(f"{name}=={version} --hash=sha256:{stage.sha(path)}\n")
    assert (dest/"requirements.lock").read_text() == "".join(lock)
    expected["requirements.lock"] = stage.sha(dest/"requirements.lock")
    assert (dest/"SHA256SUMS").read_text() == "".join(f"{h}  {k}\n" for k, h in sorted(expected.items()))
    expected["SHA256SUMS"] = stage.sha(dest/"SHA256SUMS")
    assert len(expected) == 32
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES"):
        assert (dest/"package"/name).read_bytes() == (args["package"]/name).read_bytes()
    assert {str(p.relative_to(dest)): stage.sha(p) for p in dest.rglob("*") if p.is_file()} == expected
    assert not any(str(tmp_path).encode() in p.read_bytes() for p in dest.rglob("*") if p.is_file())
    for path in [dest, *dest.rglob("*")]:
        executable = str(path.relative_to(dest)) in {"package/libexec/dock", "package/bin/ud2"}
        assert not path.is_symlink()
        assert stat.S_IMODE(path.stat().st_mode) == (0o755 if path.is_dir() or executable else 0o644)
    with pytest.raises(FileExistsError):
        context.export(**args)


@pytest.mark.parametrize("fault", [
    "stale", "old-wheel-manifest", "rehashed-wheel-manifest", "changed", "missing",
    "unselected", "extra-wheel", "wheel-link", "manifest-link", "package-link", "dest-link",
    "nested", "hardlink", "extra", "augmented", "mixed", "rustc", "annotation", "noexec",
    "requirements", "host-path", "not-elf", "elf-path", "empty-cache", "no-notice",
])
def test_closed_inputs_and_no_overwrite(tmp_path, monkeypatch, fault):
    args = inputs(tmp_path, monkeypatch)
    pkg, wh = args["package"], args["wheelhouse"]
    selected, = wh.glob("numpy-*.whl")
    index = wh.parent/"log/dependencies.sha256"
    if fault == "stale":
        args["manifest_sha256"] = "f"*64
    elif fault == "old-wheel-manifest":
        args["wheel_manifest_sha256"] = "0"*64
    elif fault == "rehashed-wheel-manifest":
        index.write_bytes(index.read_bytes()[::-1])
        args["wheel_manifest_sha256"] = stage.sha(index)
    elif fault == "changed":
        selected.write_bytes(b"different")
    elif fault == "missing":
        selected.unlink()
    elif fault == "unselected":
        next(wh.glob("aux0-*.whl")).write_bytes(b"different")
    elif fault == "extra-wheel":
        (wh/"foreign.whl").touch()
    elif fault in ("wheel-link", "manifest-link", "package-link"):
        path = {"wheel-link": selected, "manifest-link": index, "package-link": pkg}[fault]
        path.rename(tmp_path/"real")
        path.symlink_to(tmp_path/"real")
    elif fault == "dest-link":
        (tmp_path/"alias").symlink_to(tmp_path)
        args["dest"] = tmp_path/"alias/export"
    elif fault == "nested":
        args["dest"] = pkg/"export"
    elif fault == "hardlink":
        os.link(pkg/"bin/ud2", tmp_path/"sibling")
    elif fault in ("extra", "augmented"):
        (pkg/"data.sdf").touch()
        if fault == "augmented":
            args["manifest_sha256"] = seal(pkg)
    elif fault == "mixed":
        (pkg/"ud2/cli.py").write_text("# other package")
    elif fault == "rustc":
        args["manifest_sha256"] = seal(pkg, build="rustc-development")
    elif fault == "annotation":
        args["manifest_sha256"] = seal(pkg, source=str(tmp_path))
    elif fault == "noexec":
        (pkg/"bin/ud2").chmod(0o600)
    elif fault == "empty-cache":
        (pkg/"ud2/__pycache__").mkdir()
    elif fault == "no-notice":
        (pkg/"THIRD_PARTY_NOTICES").unlink()
        args["manifest_sha256"] = seal(pkg)
    elif fault == "elf-path":
        with (pkg/"libexec/dock").open("ab") as out:
            out.write(b"/home/fixture/build-root")
        args["manifest_sha256"] = seal(pkg)
    elif fault in ("requirements", "host-path", "not-elf"):
        path = {"requirements": "requirements.txt", "host-path": "ud2/cli.py", "not-elf": "libexec/dock"}[fault]
        (pkg/path).write_bytes(b"# /home/fixture/private\n")
        args["manifest_sha256"] = seal(pkg)
    with pytest.raises((OSError, ValueError)):
        context.export(**args)
    assert not args["dest"].exists()


@pytest.mark.parametrize("requires", [
    ("numpy",), ("numpy", "pillow", "unknown"), ("numpy>1000", "pillow"),
    ("numpy", "pillow", "aux0"), ("numpy", "pillow", "aux0; python_version >= '3.12'"),
])
def test_dependency_graph_must_equal_the_four_pins(tmp_path, monkeypatch, requires):
    args = inputs(tmp_path, monkeypatch, requires)
    with pytest.raises(ValueError):
        context.export(**args)
    assert not args["dest"].exists()
