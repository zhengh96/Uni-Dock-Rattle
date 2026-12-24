"""Run only the native release gate. Read back the log in a separate process."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree

from scripts.native_identity import identity


COMMAND = ["scripts/ci.sh", "rattle"]
SCHEMA = "native-release-receipt-v1"
OUTPUTS = {
    "native-*": ("job.json", "actions.json", "hashes.json", "native.json", "dock", "dock.verdict"),
    "ci-rattle.*": ("tests.xml", "release/manifest.json", "release/libexec/dock",
                    "dispatcher/summary.json", "ff-sources/summary.json", "tyk2/summary.json"),
}
# License and attribution texts that scripts/stage.py copies into every package.
RIGHTS = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES")


def _file(path):
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"missing or linked evidence: {path.name}")
    return path


def _digest(path):
    with _file(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate evidence key")
    return result


def _read(path):
    data = json.loads(_file(path).read_bytes(), object_pairs_hook=_unique)
    if not isinstance(data, dict):
        raise ValueError(f"expected object in {path.name}")
    return data


def _publish(path, data):
    # Same-filesystem link publishes complete bytes and fails if the name exists.
    with NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        os.fsync(temp.fileno())
        os.link(temp.name, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def _members(directory):
    if directory.is_symlink():
        raise ValueError("linked package directory")
    for path in directory.iterdir():
        if path.is_symlink():
            raise ValueError(f"linked package member: {path.name}")
        if path.is_dir():
            yield from _members(path)
        else:
            yield path


def _evidence(job):
    build = job / "project/build"
    files = {"gate.log": _digest(job / "gate.log")}
    for pattern, names in OUTPUTS.items():
        for directory in build.glob(pattern):
            paths = {directory / name for name in names}
            if pattern == "native-*":
                paths.update(p for p in directory.iterdir() if p.is_file())
            elif os.path.lexists(directory / "release"):
                paths.update(_members(directory / "release"))
                paths.update(job / "project/evidence" / name
                             for name in ("development-tyk2.json", "ff-source-reference.json"))
            for path in paths:
                if os.path.lexists(path):
                    files[str(path.relative_to(job))] = _digest(path)
    return files


def _package(job, ci, files, verdict):
    root = ci / "release"
    project = job / "project"
    manifest = _read(root / "manifest.json")
    # Derive the payload from the reviewed export. Never follow manifest paths.
    names = {"bin/ud2", "pipeline.py", "versions.env", "requirements.txt", *RIGHTS}
    names.update(str(path.relative_to(project)) for package in ("ud2", "unidock_rattle", "unidock_engine")
                 for path in (project / package).rglob("*.py"))
    expected = {name: _digest(project / name) for name in names}
    expected["libexec/dock"] = verdict
    required = {"ud2/cli.py", "ud2/runner.py", "unidock_rattle/api/python/pipeline.py",
                "unidock_engine/api/python/pipeline.py"}
    if (manifest["build"] != "rattle" or manifest["sha256"] != expected or not required <= names
            or not all(os.access(root / name, os.X_OK) for name in ("bin/ud2", "libexec/dock"))):
        raise ValueError("different staged package or missing entry")
    prefix = str(root.relative_to(job)) + "/"
    actual = {key.removeprefix(prefix): sha for key, sha in files.items() if key.startswith(prefix)}
    # The isolated workflow interpreter may write these after staging. Seal
    # their bytes too, and only allow caches for known Python modules.
    caches = {str(path.parent / "__pycache__" / f"{path.stem}.{sys.implementation.cache_tag}.pyc")
              for path in map(Path, names) if path.suffix == ".py"}
    if (any(actual.get(k) != v for k, v in expected.items())
            or actual.keys() - expected.keys() - caches - {"manifest.json"}):
        raise ValueError("unlisted or changed release file")
    return actual["manifest.json"], actual["bin/ud2"]


def _junit(path):
    try:
        root = ElementTree.parse(path).getroot()
    except (ElementTree.ParseError, LookupError) as exc:
        raise ValueError("malformed JUnit report") from exc
    if root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite":
        raise ValueError("expected the single pytest suite from ci.sh")
    suite = root[0]
    cases = suite.findall("testcase")
    skipped = sum(case.find("skipped") is not None for case in cases)
    if (len(cases) != int(suite.attrib["tests"]) or skipped != int(suite.attrib["skipped"])
            or len(cases) == skipped or any(not case.get("name") for case in cases)
            or any(int(suite.attrib[k]) for k in ("failures", "errors"))
            or root.find(".//failure") is not None or root.find(".//error") is not None):
        raise ValueError("empty, failed or inconsistent pytest suite")


def _regressions(job, ci, manifest, cli):
    _junit(ci / "tests.xml")
    dispatcher = _read(ci / "dispatcher/summary.json")
    cases = dispatcher["cases"]
    if (dispatcher["build"] != "rattle" or dispatcher["manifest"] != manifest
            or dispatcher["routes"] != ["cli", "python"]
            or not re.fullmatch("[0-9a-f]{64}", dispatcher["dispatcher"])
            or not isinstance(cases, dict) or set(cases) != {"score", "selected", "cartesian", "screen"}
            or dispatcher["template"] != cases["score"]
            or any(type(row["records"]) is not int or row["records"] <= 0
                   or not re.fullmatch("[0-9a-f]{64}", row["sha256"]) for row in cases.values())):
        raise ValueError("incomplete or mismatched dispatcher")
    evidence = job / "project/evidence"
    ff = _read(ci / "ff-sources/summary.json")
    if (ff["manifest"] != manifest or ff["executable"] != cli or not ff["cases"]
            or ff["cases"] != _read(evidence / "ff-source-reference.json")["cases"]):
        raise ValueError("incomplete or mismatched force-field results")
    tyk = _read(ci / "tyk2/summary.json")
    reference = _read(evidence / "development-tyk2.json")
    if (tyk["binary"] != cli or tyk["precision"] != "binary64"
            or tyk["inputs"] != reference["inputs"]
            or any(type(tyk[k]) is not int or tyk[k] != reference[k] for k in ("threads", "seed"))
            or not isinstance(tyk["cases"], dict) or not tyk["cases"]
            or set(tyk["cases"]) != set(reference["cases"])
            or any(not isinstance(row, dict) or type(row["returncode"]) is not int or row["returncode"] != 0
                   or "error" in row or not isinstance(row["poses"], list) or not row["poses"]
                   or any(not isinstance(p, dict) or not p for p in row["poses"])
                   or not re.fullmatch("[0-9a-f]{64}", row["sha256"])
                   for row in tyk["cases"].values())):
        raise ValueError("incomplete or mismatched TYK2 results")


def _complete(job, files, source):
    build = job / "project/build"
    selected = {}
    for pattern, names in OUTPUTS.items():
        roots = list(build.glob(pattern))
        if len(roots) != 1 or any(str((roots[0] / name).relative_to(job)) not in files for name in names):
            raise ValueError(f"incomplete or ambiguous {pattern} evidence")
        selected[pattern] = roots[0]
    native = selected["native-*"]
    launch = _read(native / "job.json")
    if (launch["source"] != source["revision"] or launch["source_sha256"] != source["sha256"]
            or launch["diagnostic_stage2"] is not False):
        raise ValueError("different source or diagnostic compiler")
    report = _read(native / "native.json")
    codes = report["exit_codes"]
    if (not isinstance(codes, dict) or not codes or not isinstance(report["mutations"], dict)
            or codes.keys() != report["mutations"].keys()
            or any(type(code) is not int or code != 1 for code in codes.values())):
        raise ValueError("native negative control exits disagree with the diagnostic inventory")
    captures = {Path(name).name: digest for name, digest in files.items()
                if Path(name).parent == native.relative_to(job)}
    if (report["log"] != captures["actions.json"]
            or report["artifacts"] != _read(native / "hashes.json")
            or any(captures[Path(k).name] != v for k, v in report["artifacts"].items())
            or any(captures[k + ".log"] != v for k, v in report["mutations"].items())):
        raise ValueError("native evidence mismatch")
    expected = report["artifacts"]["dock/dock.verdict"]
    ci = selected["ci-rattle.*"]
    manifest, cli = _package(job, ci, files, expected)
    _regressions(job, ci, manifest, cli)
    for name, digest in files.items():
        if Path(name).name in ("dock", "dock.verdict") and digest != expected:
            raise ValueError("release engine or verdict mismatch")


def _exit(record):
    code = record["returncode"]
    if code is None or (code == 0 and record["error"]):
        status = 125
    else:
        status = 128 - code if code < 0 else code
    source = record["source"]
    return status, f"{status} {source['revision']} {source['sha256']}\n".encode()


def run(revision):
    project = Path.cwd()
    job = project.parent
    if project.name != "project" or Path(__file__).resolve().parents[1] != project:
        raise ValueError("launch from a private JOB/project export")
    for path in (project / "build", job / "receipt.json", job / "exit"):
        if os.path.lexists(path):
            raise FileExistsError(path)
    source = identity(project, toolchain=False)
    if source != {"revision": revision, "sha256": os.environ.get("UNIDOCK_SOURCE_SHA256")}:
        raise ValueError("release source differs from the external pin")
    error = code = None
    with (job / "gate.log").open("xb") as log:
        started = datetime.now(timezone.utc)
        try:
            code = subprocess.run(COMMAND, stdin=subprocess.DEVNULL, stdout=log,
                                  stderr=subprocess.STDOUT).returncode
        except OSError as exc:
            error = f"launch: {exc}"
        ended = datetime.now(timezone.utc)
        os.fsync(log.fileno())
    files = {}
    try:
        files = _evidence(job)
        if code == 0:
            if identity(project, toolchain=False) != source:
                raise ValueError("release source changed")
            _complete(job, files, source)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        # An unreadable artifact must not erase a completed child's return code.
        error = error or f"evidence: {exc}"
        if not files:
            files = {"gate.log": _digest(job / "gate.log")}
    record = dict(schema=SCHEMA, command=COMMAND, source=source, started_utc=started.isoformat(),
                  ended_utc=ended.isoformat(), returncode=code, signal=-code if code and code < 0 else None,
                  error=error, files=files)
    status, marker = _exit(record)
    files["exit"] = hashlib.sha256(marker).hexdigest()
    _publish(job / "receipt.json", (json.dumps(record, sort_keys=True, indent=2) + "\n").encode())
    _publish(job / "exit", marker)
    return status


def verify(job, sha256):
    job = job.resolve(strict=True)
    data = _file(job / "receipt.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("receipt differs from independently recorded digest")
    record = json.loads(data, object_pairs_hook=_unique)
    status, marker = _exit(record)
    if (record["schema"] != SCHEMA or record["command"] != COMMAND or
            _file(job / "exit").read_bytes() != marker or
            record["files"] != dict(_evidence(job), exit=hashlib.sha256(marker).hexdigest())):
        raise ValueError("changed command, exit or gate evidence")
    if status == 0:
        _complete(job, record["files"], record["source"])
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    commands.add_parser("run").add_argument("revision")
    check = commands.add_parser("verify")
    check.add_argument("job", type=Path)
    check.add_argument("sha256")
    check.add_argument("--log", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "run":
            os.umask(0o077)
            return run(args.revision)
        status = verify(args.job, args.sha256)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    if args.log:
        try:
            with (args.job / "gate.log").open("rb") as log, os.fdopen(os.dup(1), "wb") as output:
                shutil.copyfileobj(log, output)
        except OSError:
            return 74
    return int(status != 0)


if __name__ == "__main__":
    raise SystemExit(main())
