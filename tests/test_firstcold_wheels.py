"""In-memory synthetic distributions. No installation or extraction."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest

from scripts import firstcold_wheels as wheels


INFO = "small-1.2.dist-info/"
NAME = "small-1.2-py3-none-any.whl"


def fixture(version="2.4", fault=""):
    path = INFO + ("" if version == "2.1" else "licenses/") + "LICENSE"
    meta = f"Metadata-Version: {version}\nName: Small\nVersion: 1.2\nLicense: MIT\n"
    if fault != "undeclared":
        meta += "License-File: LICENSE\n"
    files = {
        INFO + "METADATA": meta.encode(),
        INFO + "WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        "small.libs/component.so": b"\x7fELFmock",
        "small/bin/app": b"\x7fELFmock2",
        "small/fonts/demo.ttf": b"font",
        "small/NOTICE.txt": b"third party",
        "small/lib.a": b"!<arch>\npayload",
        path: b"terms",
    }
    if fault == "wrong path":
        files[INFO + "LICENSE"] = files.pop(path)
    if fault in ("shared suffix", "nested only"):
        files[INFO + "licenses/subdir/LICENSE"] = b"other terms"
        if fault == "nested only":
            del files[path]
    if fault == "empty":
        files[path] = b""
    if fault == "renamed":
        files[INFO + "METADATA"] = meta.replace("Small", "Other").encode()
    if fault == "tags":
        files[INFO + "WHEEL"] = files[INFO + "WHEEL"].replace(b"py3", b"py2")
    rows = []
    for name, data in files.items():
        digest = urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
        rows.append(f"{name},sha256={digest},{len(data)}\n")
    if fault == "modified":
        files[path] = b"substitute"
    if fault == "omitted":
        rows.pop()
    files[INFO + "RECORD"] = ("".join(rows) + INFO + "RECORD,,\n").encode()
    raw = BytesIO()
    with ZipFile(raw, "w") as archive:
        for name, payload in files.items():
            archive.writestr(name, payload)
    return raw.getvalue()


@pytest.mark.parametrize("version", ["2.1", "2.4", "2.5"])
def test_declared_paths_and_native_members(version):
    raw = fixture(version)
    report = wheels.inspect(raw, NAME, sha256(raw).hexdigest())
    expected = INFO + ("" if version == "2.1" else "licenses/") + "LICENSE"
    assert report["declared"] == [expected]
    assert report["texts"].keys() == {expected, "small/NOTICE.txt"}
    assert report["archives"].keys() == {"small/lib.a"}
    assert report["elf"].keys() == {"small.libs/component.so", "small/bin/app"}
    assert report["fonts"].keys() == {"small/fonts/demo.ttf"}
    assert report["metadata_sha256"] and report["record_sha256"]


def test_legacy_missing_declaration_stays_visible():
    raw = fixture("2.1", "undeclared")
    report = wheels.inspect(raw, NAME, sha256(raw).hexdigest())
    assert report["declared"] == []
    assert INFO + "LICENSE" in report["texts"]
    assert "no-license-file-header" in report["review"]


def test_shared_suffix_keeps_declared_path_distinct():
    raw = fixture(fault="shared suffix")
    report = wheels.inspect(raw, NAME, sha256(raw).hexdigest())
    assert report["declared"] == [INFO + "licenses/LICENSE"]
    assert INFO + "licenses/subdir/LICENSE" in report["texts"]
    assert "additional-notice-candidates" in report["review"]


@pytest.mark.parametrize("fault", [
    "modified", "omitted", "tags", "empty", "renamed", "wrong path", "nested only",
])
def test_inconsistent_inner_record_rejected_even_with_new_outer_pin(fault):
    raw = fixture(fault=fault)
    with pytest.raises(ValueError):
        wheels.inspect(raw, NAME, sha256(raw).hexdigest())


def test_external_pin_precedes_metadata():
    with pytest.raises(ValueError, match="pin"):
        wheels.inspect(b"no archive", NAME, sha256(fixture()).hexdigest())


def test_wheelhouse_pins_are_closed():
    raw = ("f" * 64 + "  wheelhouse/" + NAME + "\n").encode()
    assert wheels.manifest(raw, {NAME}) == {NAME: "f" * 64}
    for bad in [raw * 2, raw.replace(b"wheelhouse/", b"other/"), raw.replace(b"  ", b" ")]:
        with pytest.raises(ValueError):
            wheels.manifest(bad, {NAME})
    with pytest.raises(ValueError):
        wheels.manifest(raw, {NAME, "unknown.whl"})
