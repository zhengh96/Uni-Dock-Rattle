"""Read the exact retained UDR-VERIFY-CLEAN01 tree, including generated files."""
import argparse
from base64 import urlsafe_b64encode
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import stat
from zipfile import ZipFile


WHEELS = "2ec241690b83654e95fdedc82823566007f3f9e3a9aad472d83b7914ecc74ca9"
INSTALLED = "60668b1737bce78807079576e95fa0d5409e33c349cddf73ac24f812be1ef790"
PRIOR = "95f5bb598ae382454e79ee492e0001b47a93731ff5c52ca043d8147296bddc55"
VERSIONS = {"numpy": "2.5.5", "pyyaml": "6.0.5", "rdkit": "2026.9.3", "pillow": "13.0.0"}
SITE = "clean/lib/python3.12/site-packages/"
LINKS = {"clean/bin/python", "clean/bin/python3", "clean/bin/python3.12", "clean/lib64"}
VENV = {"clean/bin/activate", "clean/bin/activate.csh", "clean/bin/activate.fish",
        "clean/bin/Activate.ps1", "clean/pyvenv.cfg"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, pin):
    require(stat.S_ISREG(path.lstat().st_mode), "expected regular file")
    data = path.read_bytes()
    require(sha256(data).hexdigest() == pin, "digest mismatch")
    return data


def listing(root, name, pin):
    result = {}
    for line in pinned(root / name, pin).decode().splitlines():
        digest, key = line.split("  ", 1)
        require(key not in result, "duplicate manifest entry")
        result[key] = digest
    return result


def walk(directory):
    for path in directory.iterdir():
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            yield from walk(path)
        else:
            require(stat.S_ISREG(mode) or stat.S_ISLNK(mode), "unexpected file type")
            yield path, stat.S_ISLNK(mode)


def rows(raw):
    result = {}
    for key, digest, size in csv.reader(StringIO(raw.decode()), strict=True):
        require(key not in result, "duplicate RECORD entry")
        result[key] = digest, size
    return result


def fields(data):
    encoded = urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
    return "sha256=" + encoded, str(len(data))


def distribution(name, wheel, previous, take):
    info = f"{name}-{VERSIONS[name]}.dist-info/"
    record = info + "RECORD"
    original, hashes, additions = {record: ("", "")}, {}, {}
    with ZipFile(BytesIO(wheel)) as z:
        raw = z.read(record)
        for member in z.infolist():
            if member.is_dir() or member.filename == record:
                continue
            key = member.filename
            require(key not in original, "duplicate archive entry")
            data = take(SITE + key)
            require(data == z.read(member), "installed payload differs from wheel")
            original[key] = fields(data)
            hashes[key] = sha256(data).hexdigest()
            if key.endswith(".py"):
                path = PurePosixPath(key)
                cache = path.parent / "__pycache__" / (path.stem + ".cpython-312.pyc")
                take(SITE + str(cache))
                additions[str(cache)] = "", ""
        require(rows(raw) == original, "archive RECORD mismatch")

    # pip leaves the bytecode rows unhashed. Only the external manifest binds them.
    caches = len(additions)
    for item, value in (("INSTALLER", b"pip\n"), ("REQUESTED", b"")):
        data = take(SITE + info + item)
        require(data == value, "unexpected installer metadata")
        additions[info + item] = fields(data)
    commands = ("f2py", "numpy-config") if name == "numpy" else ()
    for command in commands:
        additions["../../../bin/" + command] = fields(take("clean/bin/" + command))
    installed = take(SITE + record)
    require(raw != installed and rows(installed) == original | additions, "installed RECORD mismatch")

    expected = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    missing = previous["missing"]
    require(previous["expected_sha256"] == sha256(expected).hexdigest()
            and previous["expected"] == len(hashes) == previous["matched"] + len(missing)
            and len(set(missing)) == len(missing) and set(missing) <= hashes.keys(),
            "different baseline payload or missing paths")
    return dict(payload=len(hashes), recovered=len(missing), cache=caches,
                commands=len(commands), installer=2, rewritten_record=1)


def replay(root):
    require(not root.is_symlink() and all(stat.S_ISDIR((root / name).lstat().st_mode)
                                          for name in ("clean", "wheels")), "expected directories")
    wheels = listing(root, "wheel.sha256", WHEELS)
    pending = listing(root, "installed.sha256", INSTALLED)
    prior = json.loads(pinned(root / "prior.json", PRIOR))
    require(prior["complete"] is False and prior["wheel_list"] == WHEELS
            and prior["wheels"].keys() == VERSIONS.keys(), "different prior report")
    files, links = set(), set()
    for path, link in walk(root / "clean"):
        (links if link else files).add(path.relative_to(root).as_posix())
    require(links == LINKS and files == pending.keys(), "different installation file set")

    def take(key):
        require(key in pending, "missing or multiply classified installation file")
        return pinned(root / key, pending.pop(key))

    require(wheels.keys() == {"wheels/" + p.name for p in (root / "wheels").iterdir()},
            "different wheel set")
    reports = {}
    for key, digest in wheels.items():
        name, version, _ = Path(key).name.split("-", 2)
        require(name not in reports and VERSIONS.get(name) == version, "unexpected wheel")
        previous = prior["wheels"][name]
        require(previous["wheel_sha256"] == digest, "prior wheel mismatch")
        reports[name] = distribution(name, pinned(root / key, digest), previous, take)
    require(reports.keys() == VERSIONS.keys() and pending.keys() == VENV,
            "unclassified file or missing distribution")
    for key in VENV:
        take(key)
    return dict(schema="preview-extras-v1", installed=INSTALLED, wheel_list=WHEELS, prior=PRIOR,
                regular_files=len(files), wheels=reports, venv_files=len(VENV),
                unchecked_link_targets=len(links), scope="archived installation bytes only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.snapshot), sort_keys=True, indent=2))
