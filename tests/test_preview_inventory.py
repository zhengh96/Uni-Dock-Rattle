"""Inert synthetic wheels. No package installation or model loading."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest

from scripts import preview_inventory as inv

INFO = "sample-1.0.dist-info/"
TEXT = INFO + "licenses/docs/TERMS"
META = (b"Metadata-Version: 2.4\nName: Sample\nVersion: 1.0\nLicense-Expression: MIT\n"
        b"License-File: docs/TERMS\nRequires-Dist: dep>=1\n"
        b'Requires-Dist: docs; extra == "docs"\nRequires-Python: >=3.12\n\n')


def archive(fault=None):
    payload = {
        INFO + "METADATA": META, TEXT: b"terms", "sample/NOTICE": b"notice",
        "sample/extra.bin": b"\x7fELFdata", "sample.libs/foo.so": b"\x7fELFshared",
        "sample/asset.ttf": b"font", "sample/util.a": b"!<arch>\n",
        "sample/blob.gz": b"\x1f\x8bcompressed",
    }
    if fault == "empty":
        payload[TEXT] = b""
    if fault == "missing":
        del payload[TEXT]
    if fault == "wrong version":
        payload[INFO + "METADATA"] = META.replace(b"Version: 1.0", b"Version: 1.1")
    if fault == "escape":
        payload["sample/../NOTICE"] = b"notice"
    rows = []
    for name, body in payload.items():
        digest = urlsafe_b64encode(sha256(body).digest()).decode().rstrip("=")
        rows.append(f"{name},sha256={digest},{len(body)}\n")
    if fault == "duplicate":
        rows.append(rows[0])
    if fault == "changed":
        payload["sample/extra.bin"] = b"\x7fELFedit"
    if fault == "unlisted":
        payload["sample/missing"] = b"absent from record"
    if fault == "extra":
        del payload["sample/extra.bin"]
    payload[INFO + "RECORD"] = ("".join(rows) + INFO + "RECORD,,\n").encode()
    out = BytesIO()
    with ZipFile(out, "w") as z:
        for name, data in payload.items():
            z.writestr(name, data)
    return out.getvalue()


def test_declared_terms_and_additional_material():
    raw = archive()
    result = inv.inspect(raw, "sample", "1.0", sha256(raw).hexdigest())
    assert result["declared"] == [TEXT]
    assert result["texts"] == {TEXT: sha256(b"terms").hexdigest(),
                               "sample/NOTICE": sha256(b"notice").hexdigest()}
    assert result["fonts"] == {"sample/asset.ttf": sha256(b"font").hexdigest()}
    assert result["elf"].keys() == {"sample/extra.bin", "sample.libs/foo.so"}
    assert result["archives"].keys() == {"sample/util.a"}
    assert result["compressed"].keys() == {"sample/blob.gz"}
    assert result["dependencies"] == ["dep"]
    assert result["files"] == 9


@pytest.mark.parametrize("fault,reason", [
    ("empty", "license"), ("missing", "license"), ("wrong version", "identity"),
    ("escape", "path"), ("duplicate", "RECORD"), ("changed", "RECORD"),
    ("unlisted", "RECORD"), ("extra", "RECORD"),
])
def test_record_or_metadata_counterexample(fault, reason):
    raw = archive(fault)
    with pytest.raises(ValueError, match=reason):
        inv.inspect(raw, "sample", "1.0", sha256(raw).hexdigest())


def test_rewritten_record_cannot_replace_an_external_digest():
    with pytest.raises(ValueError, match="pin"):
        inv.inspect(archive("missing"), "sample", "1.0", sha256(archive()).hexdigest())


def test_requirements_cover_every_archive():
    deps = {"sample": {"version": "1.0", "requires": ["dep>=1", 'docs; extra == "docs"']},
            "dep": {"version": "1.1", "requires": []}}
    assert inv.closure(["Sample==1.0"], deps) == ["sample"]
    for invalid in ("dep>1.1", "missing", "dep[docs]"):
        deps["sample"]["requires"] = [invalid]
        with pytest.raises(ValueError, match="requirement"):
            inv.closure(["Sample==1.0"], deps)
    deps["sample"]["requires"] = []
    with pytest.raises(ValueError, match="unused"):
        inv.closure(["Sample==1.0"], deps)


@pytest.mark.parametrize("field", ["texts", "fonts", "bundled_names", "label", "version"])
def test_reconcile_with_prior_installation(field):
    raw = archive()
    wheel = inv.inspect(raw, "sample", "1.0", sha256(raw).hexdigest())
    observed = {k: wheel[k] for k in ("texts", "fonts", "label", "version")}
    observed["bundled_names"] = ["sample.libs/foo.so"]
    inv.check_observed(wheel, observed, "sample")
    observed[field] = None
    with pytest.raises(ValueError, match="installed|bundled"):
        inv.check_observed(wheel, observed, "sample")


def test_transfer_pin_precedes_payload_review(tmp_path):
    (tmp_path / "transfer.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="transfer digest"):
        inv.inventory(tmp_path, tmp_path / "absent", tmp_path / "absent")


@pytest.mark.parametrize("marker", ['python_version == "3.12"', 'sys_platform == "linux"',
                                    'python_full_version == "3.12.2" and platform_machine == "x86_64"'])
def test_missing_target_dependency_even_on_other_audit_hosts(monkeypatch, marker):
    from packaging import markers

    foreign = markers.default_environment()
    foreign.update(python_version="3.11", python_full_version="3.11.5",
                   sys_platform="darwin", platform_machine="arm64")
    monkeypatch.setattr(markers, "default_environment", lambda: foreign.copy())
    wheels = {"sample": {"version": "1.0", "requires": [f"absent; {marker}"]}}
    with pytest.raises(ValueError, match="unsatisfied"):
        inv.closure(["Sample==1.0"], wheels)
    wheels["sample"]["requires"] = ['other; python_version < "3.12" or sys_platform == "darwin"']
    assert inv.closure(["Sample==1.0"], wheels) == ["sample"]


@pytest.mark.parametrize("field", ["platform_release", "platform_version"])
def test_unrecorded_kernel_condition_is_not_inherited(field):
    with pytest.raises(ValueError, match="unrecorded"):
        list(inv.active([f'dep; {field} == "unknown"']))
