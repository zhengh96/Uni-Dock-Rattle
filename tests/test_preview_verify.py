"""Offline checks on inert wheel data and a synthetic installation."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

import pytest

from scripts import preview_inventory as inv


INFO = "sample-1.0.dist-info"
ARCHIVE = "sample-1.0-py3-none-any.whl"
LIB = "sample.libs/libfoo.so"
MODULE = "sample/__init__.py"
RECORD = f"{INFO}/RECORD"


def line(key, data):
    digest = urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
    return f"{key},sha256={digest},{len(data)}\n"


def put(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


@pytest.fixture
def sample(tmp_path, monkeypatch):
    site = tmp_path / "site"
    payload = {LIB: b"\x7fELFold", MODULE: b"raise RuntimeError('never import')\n",
               "sample/data": b"input", f"{INFO}/METADATA": b"Name: Sample\nVersion: 1.0\n"}
    rows = "".join(line(k, v) for k, v in payload.items()) + f"{RECORD},,\n"
    buf = BytesIO()
    with ZipFile(buf, "w") as wheel:
        for key, data in payload.items():
            wheel.writestr(key, data)
            put(site, key, data)
        wheel.writestr(RECORD, rows)
    put(tmp_path / "wheels", ARCHIVE, buf.getvalue())
    wheel_list = tmp_path / "wheel.sha256"
    wheel_list.write_text(f"{sha256(buf.getvalue()).hexdigest()}  wheels/{ARCHIVE}\n")
    monkeypatch.setattr(inv, "WHEELS", sha256(wheel_list.read_bytes()).hexdigest())
    monkeypatch.setattr(inv.consumer, "RUNTIME", {"sample": "1.0"})
    installer = f"{INFO}/INSTALLER"
    put(site, installer, b"pip\n")
    put(site, RECORD, (rows + line(installer, b"pip\n")).encode())
    return site, wheel_list


def verify(sample):
    from scripts import preview_verify

    return preview_verify.verify(*sample)


def test_read_only_with_installer_additions(sample):
    site, _ = sample
    put(site, "sample/__pycache__/__init__.cpython-312.pyc", b"unverified")
    put(site, "unrelated/other.py", b"unrelated")
    before = {p: p.read_bytes() for p in site.rglob("*") if p.is_file()}
    result = verify(sample)
    assert result["wheel_list"] == inv.WHEELS
    assert result["wheels"]["sample"]["matched"] == 4
    assert result["wheels"]["sample"]["elf"] == 1
    assert result["wheels"]["sample"]["python"] == 1
    assert result["wheels"]["sample"]["ignored_cache_files"] == 1
    assert result["wheels"]["sample"]["installer_files"] == 1
    assert result == verify(sample)
    assert before == {p: p.read_bytes() for p in site.rglob("*") if p.is_file()}


@pytest.mark.parametrize("key", [LIB, MODULE, "sample/data", f"{INFO}/METADATA"])
def test_same_name_rewritten_local_receipt(sample, key):
    site, _ = sample
    local = site / RECORD
    original = (site / key).read_bytes()
    new = original[:-1] + b"x"
    local.write_text(local.read_text().replace(line(key, original), line(key, new)))
    put(site, key, new)
    with pytest.raises(ValueError, match="installed bytes"):
        verify(sample)


@pytest.mark.parametrize("extra", ["sample/extra.so", "sample/__pycache__/extra.py",
                                   f"{INFO}/extra", "sample.libs/lib2.so"])
def test_unrecorded_file_in_owned_tree(sample, extra):
    put(sample[0], extra, b"unrecorded")
    with pytest.raises(ValueError, match="unexpected installed"):
        verify(sample)


@pytest.mark.parametrize("fault", ["root link", "parent link", "file link", "hard link", "missing"])
def test_missing_or_aliased_payload(sample, fault):
    site, listing = sample
    path = site / LIB
    if fault == "missing":
        path.unlink()
    elif fault == "hard link":
        (site / "link").hardlink_to(path)
    else:
        target = {"root link": site, "parent link": path.parent, "file link": path}[fault]
        other = target.rename(listing.parent / "outside")
        target.symlink_to(other)
    with pytest.raises((ValueError, FileNotFoundError)):
        verify(sample)


@pytest.mark.parametrize("fault", ["duplicate", "missing", "wrong size", "self"])
def test_changed_installed_record_only(sample, fault):
    record = sample[0] / RECORD
    text = record.read_text()
    first = text.splitlines(keepends=True)[0]
    altered = {"duplicate": text + first, "missing": text[len(first):],
               "wrong size": text.replace(",7\n", ",9\n", 1),
               "self": text.replace(f"{RECORD},,", f"{RECORD},,1")}
    record.write_text(altered[fault])
    with pytest.raises(ValueError, match="RECORD"):
        verify(sample)


@pytest.mark.parametrize("rewrite", [False, True])
def test_changed_wheel_cannot_supply_new_reference(sample, rewrite):
    _, listing = sample
    file = listing.parent / "wheels" / ARCHIVE
    file.write_bytes(b"changed")
    if rewrite:
        listing.write_text(f"{sha256(b'changed').hexdigest()}  wheels/{ARCHIVE}\n")
    with pytest.raises(ValueError, match="inventory input"):
        verify(sample)


def test_extra_wheel(sample):
    directory = sample[1].parent / "wheels"
    put(directory, "old.whl", b"extra")
    with pytest.raises(ValueError, match="installation inputs"):
        verify(sample)


def test_missing_directory_does_not_hide_other_differences(sample):
    from scripts import preview_verify

    site, _ = sample
    (site / LIB).unlink()
    (site / LIB).parent.rmdir()
    (site / MODULE).write_bytes(b"changed")
    with pytest.raises(preview_verify.Mismatch) as err:
        verify(sample)
    assert err.value.report["complete"] is False
    details = err.value.report["wheels"]["sample"]
    assert details["matched"] == 2
    assert details["missing"] == [LIB]
    assert details["changed"] == [MODULE]
    assert details["record_mismatch"] == []


def test_correct_bytes_with_independently_stale_record(sample):
    from scripts import preview_verify

    record = sample[0] / RECORD
    record.write_text(record.read_text().replace(",7\n", ",9\n", 1))
    with pytest.raises(preview_verify.Mismatch) as err:
        verify(sample)
    details = err.value.report["wheels"]["sample"]
    assert details["matched"] == 4
    assert details["record_mismatch"] == [LIB]


def test_cli_json_and_failure_exit(sample, monkeypatch, capsys):
    script = Path(inv.__file__).with_name("preview_verify.py")
    site, listing = sample
    monkeypatch.setattr(sys, "argv", [str(script), str(site), str(listing)])
    monkeypatch.setattr(sys, "path", list(sys.path))
    runpy.run_path(str(script), run_name="__main__")
    ok = json.loads(capsys.readouterr().out)
    assert ok["complete"] is True
    assert ok["wheels"]["sample"]["version"] == "1.0"
    (site / LIB).unlink()
    with pytest.raises(SystemExit) as err:
        runpy.run_path(str(script), run_name="__main__")
    assert err.value.code == 1
    invalid = json.loads(capsys.readouterr().out)
    assert invalid["complete"] is False
    assert invalid["wheels"]["sample"]["missing"] == [LIB]
