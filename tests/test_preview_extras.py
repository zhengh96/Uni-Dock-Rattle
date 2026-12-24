"""Inert files for replaying the structure of the recorded pip installation."""
from base64 import urlsafe_b64encode
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from scripts import preview_extras as extras


SITE = Path("clean/lib/python3.12/site-packages")
DIST = "numpy-1.0.dist-info"
RECORD = f"{DIST}/RECORD"
MODULE = "numpy/x.py"
CACHE = "numpy/__pycache__/x.cpython-312.pyc"
COMMAND = "../../../bin/f2py"


def digest(data):
    return sha256(data).hexdigest()


def row(name, data):
    encoded = urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
    return f"{name},sha256={encoded},{len(data)}\n"


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def seal(root, monkeypatch):
    files = sorted(p for p in (root / "clean").rglob("*") if not p.is_symlink() and p.is_file())
    listing = "".join(f"{digest(p.read_bytes())}  {p.relative_to(root)}\n" for p in files).encode()
    put(root / "installed.sha256", listing)
    monkeypatch.setattr(extras, "INSTALLED", digest(listing))


@pytest.fixture
def sample(tmp_path, monkeypatch):
    root = tmp_path
    site = root / SITE
    data = b"raise AssertionError('never execute this')\n"
    record = row(MODULE, data) + f"{RECORD},,\n"
    wheel = root / "wheels/numpy-1.0-py3-none-any.whl"
    wheel.parent.mkdir()
    with ZipFile(wheel, "w") as z:
        z.writestr(MODULE, data)
        z.writestr(RECORD, record)
    pin = digest(wheel.read_bytes())
    listing = f"{pin}  wheels/{wheel.name}\n".encode()
    put(root / "wheel.sha256", listing)
    monkeypatch.setattr(extras, "WHEELS", digest(listing))
    monkeypatch.setattr(extras, "VERSIONS", {"numpy": "1.0"})
    expected = json.dumps({MODULE: digest(data)}, separators=(",", ":")).encode()
    prior = dict(complete=False, wheel_list=digest(listing), wheels={"numpy": dict(
        wheel_sha256=pin, expected=1, matched=0, expected_sha256=digest(expected), missing=[MODULE])})
    before = json.dumps(prior).encode()
    put(root / "prior.json", before)
    monkeypatch.setattr(extras, "PRIOR", digest(before))
    put(site / MODULE, data)
    put(site / CACHE, b"opaque")
    record += f"{CACHE},,\n"
    for key, content in [(f"{DIST}/INSTALLER", b"pip\n"), (f"{DIST}/REQUESTED", b""),
                         (COMMAND, b"wrapper"), ("../../../bin/numpy-config", b"entry")]:
        put(site / key, content)
        record += row(key, content)
    put(site / RECORD, record.encode())
    for name in ("bin/activate", "bin/activate.csh", "bin/activate.fish", "bin/Activate.ps1", "pyvenv.cfg"):
        put(root / "clean" / name, b"environment")
    for name in ("bin/python", "bin/python3", "bin/python3.12", "lib64"):
        (root / "clean" / name).symlink_to("absent")
    seal(root, monkeypatch)
    return root


def test_classify_without_loading_or_following_links(sample):
    result = extras.replay(sample)
    assert result["wheels"]["numpy"] == dict(payload=1, recovered=1, cache=1, commands=2,
                                              installer=2, rewritten_record=1)
    assert result["regular_files"] == 12
    assert result["venv_files"] == 5 and result["unchecked_link_targets"] == 4
    assert result == extras.replay(sample)


@pytest.mark.parametrize("name", [SITE / CACHE, SITE / MODULE, SITE / RECORD, SITE / DIST / "INSTALLER",
                                  "clean/bin/f2py", "clean/bin/activate"])
def test_all_categories_bound_to_the_external_list(sample, name):
    path = sample / name
    path.write_bytes(path.read_bytes() + b"!")
    with pytest.raises(ValueError, match="digest"):
        extras.replay(sample)


@pytest.mark.parametrize("name", ["wheel.sha256", "prior.json", "installed.sha256"])
def test_changed_pin_input(sample, name):
    with (sample / name).open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError, match="digest"):
        extras.replay(sample)


def test_original_wheel_contents_are_pinned(sample):
    wheel, = (sample / "wheels").iterdir()
    wheel.write_bytes(b"replacement")
    with pytest.raises(ValueError, match="digest"):
        extras.replay(sample)


def test_recovery_requires_the_specific_missing_path(sample, monkeypatch):
    prior = sample / "prior.json"
    data = prior.read_bytes().replace(MODULE.encode(), b"numpy/y.py")
    prior.write_bytes(data)
    monkeypatch.setattr(extras, "PRIOR", digest(data))
    with pytest.raises(ValueError, match="baseline"):
        extras.replay(sample)


def test_missing_wrapper_fails_even_if_local_record_is_unchanged(sample):
    (sample / "clean/bin/f2py").unlink()
    with pytest.raises(ValueError, match="file set"):
        extras.replay(sample)


@pytest.mark.parametrize("fault", ["command", "metadata", "cache", "duplicate", "missing", "wheel", "surplus"])
def test_independent_checks_even_with_fresh_tree_hashes(sample, monkeypatch, fault):
    site = sample / SITE
    record = site / RECORD
    text = record.read_text()
    if fault == "command":
        put(sample / "clean/bin/f2py", b"changed")
    elif fault == "metadata":
        key = f"{DIST}/INSTALLER"
        put(site / key, b"new\n")
        text = text.replace(row(key, b"pip\n"), row(key, b"new\n"))
    elif fault == "cache":
        other = CACHE.replace("/x.", "/y.")
        (site / CACHE).rename(site / other)
        text = text.replace(CACHE, other)
    elif fault == "duplicate":
        text += f"{CACHE},,\n"
    elif fault == "missing":
        text = text.replace(f"{CACHE},,\n", "")
    elif fault == "wheel":
        put(site / MODULE, b"changed")
    elif fault == "surplus":
        put(sample / "clean/bin/extra", b"other")
    record.write_text(text)
    seal(sample, monkeypatch)
    with pytest.raises(ValueError):
        extras.replay(sample)
