# /// script
# dependencies = ["packaging==26.4"]
# ///
"""Compare installed payloads to the four pinned preview wheels without importing them."""
import argparse
from base64 import urlsafe_b64encode
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import stat
import sys
from zipfile import ZipFile

from packaging.utils import parse_wheel_filename

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_inventory as inv
from scripts.preview_consumer_4dd4 import read, require


class Mismatch(ValueError):
    """Keep all observed differences when a structurally valid comparison fails."""

    def __init__(self, report):
        super().__init__("installed bytes or RECORD differ from the pinned wheels")
        self.report = report


def scan(path):
    """Use only wheel-derived roots. Never follow a path from an installed RECORD."""
    status = path.lstat()
    if stat.S_ISDIR(status.st_mode):
        for child in path.iterdir():
            yield from scan(child)
    else:
        require(stat.S_ISREG(status.st_mode) and status.st_nlink == 1,
                "expected unlinked regular installation file")
        yield path


def cache(key):
    path = PurePosixPath(key)
    return path.parent.name == "__pycache__" and path.suffix == ".pyc"


def recorded(site, name, info, expected, additions):
    """Cross-check local claims about immutable files after comparing their bytes."""
    record = info + "/RECORD"
    rows = {}
    for row in csv.reader(StringIO(read(site / record).decode()), strict=True):
        require(len(row) == 3 and row[0] not in rows, "invalid or duplicate installed RECORD row")
        rows[row[0]] = tuple(row[1:])
    require(rows.pop(record, None) == ("", ""), "bad installed RECORD self entry")
    mismatches = sorted(key for key, pair in expected.items() if rows.pop(key, None) != pair)
    wrappers = {"../../../bin/f2py", "../../../bin/numpy-config"} if name == "numpy" else set()
    for key in rows:
        require(key in additions or key in wrappers or cache(inv.safe(key)),
                "unexpected installed RECORD path")
    return len(wrappers & rows.keys()), mismatches


def compare(site, name, version, raw, pin, seen_roots):
    info = f"{name}-{version}.dist-info"
    record = info + "/RECORD"
    evidence = {}
    expected = {}
    extensions = set()
    with ZipFile(BytesIO(raw)) as archive:
        for key, data, digest in inv.members(archive, record):
            if key == record:
                continue
            require(not key.split("/")[0].endswith(".data"), "relocated wheel is out of scope")
            encoded = urlsafe_b64encode(bytes.fromhex(digest)).decode().rstrip("=")
            expected[key] = ("sha256=" + encoded, str(len(data)))
            evidence[key] = digest
            if data.startswith(b"\x7fELF"):
                extensions.add(key)
    require(info + "/METADATA" in expected, "missing distribution metadata")
    roots = {key.split("/")[0] for key in expected}
    require(roots.isdisjoint(seen_roots), "shared installation roots are out of scope")
    seen_roots.update(roots)
    metadata = {f"{info}/{key}" for key in ("INSTALLER", "REQUESTED", "direct_url.json")}
    found = set()
    additions = set()
    changed = set()
    caches = 0
    for root in sorted(roots):
        try:
            (site / root).lstat()
        except FileNotFoundError:
            continue
        for path in scan(site / root):
            key = path.relative_to(site).as_posix()
            if key in expected:
                if sha256(read(path)).hexdigest() == evidence[key]:
                    found.add(key)
                else:
                    changed.add(key)
            elif key in metadata:
                additions.add(key)
            elif cache(key):
                caches += 1
            else:
                require(key == record, f"unexpected installed file {key}")
    missing = expected.keys() - found - changed
    wrappers, bad_rows = recorded(site, name, info, expected, additions)
    digest = sha256(json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(version=version, wheel_sha256=pin, expected=len(expected), expected_sha256=digest,
                matched=len(found), missing=sorted(missing), changed=sorted(changed),
                record_mismatch=bad_rows, matched_bytes=sum(int(expected[k][1]) for k in found),
                elf=len(extensions & found), python=sum(k.endswith(".py") for k in found),
                ignored_cache_files=caches,
                installer_files=len(additions), external_wrappers_in_record=wrappers)


def verify(site, wheel_list):
    require(not site.is_symlink() and site.is_dir(), "expected installed site-packages directory")
    directory = wheel_list.parent / "wheels"
    require(not directory.is_symlink() and directory.is_dir(), "expected wheels directory")
    paths = set()
    wheels = {}
    roots = set()
    for line in inv.pinned(wheel_list, inv.WHEELS).decode().splitlines():
        pin, path = line.split("  ", 1)
        rel = Path(inv.safe(path))
        require(rel.parent == Path("wheels"), "unexpected wheel directory")
        name, version, _, _ = parse_wheel_filename(rel.name)
        require(name not in wheels and inv.consumer.RUNTIME.get(name) == str(version),
                "unexpected runtime wheel")
        paths.add(rel.name)
        raw = inv.pinned(directory / rel.name, pin)
        wheels[name] = compare(site, name, str(version), raw, pin, roots)
    require(wheels.keys() == inv.consumer.RUNTIME.keys() and paths == {p.name for p in directory.iterdir()},
            "incomplete or additional installation inputs")
    complete = all(w["matched"] == w["expected"] and not w["record_mismatch"] for w in wheels.values())
    report = dict(schema="preview-verify-v1", wheel_list=inv.WHEELS, wheels=wheels, complete=complete,
                  scope="wheel payloads in their own top-level directories",
                  excluded=["installer metadata", "bytecode caches", "generated commands",
                            "other site-packages entries", "import resolution"])
    if not complete:
        raise Mismatch(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("wheel_list", type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.site, args.wheel_list)
    except Mismatch as exc:
        print(json.dumps(exc.report, sort_keys=True, indent=2))
        sys.exit(1)
    print(json.dumps(result, sort_keys=True, indent=2))
