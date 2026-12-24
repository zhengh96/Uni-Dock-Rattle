"""Seal the closed UDR-PAIR403-01 collector before analysis or qualification.

Run `seal ROOT RECEIPT` once after the collector exits. Store its printed
SHA-256 immediately in an independent reviewed index. Supply that value to
`verify ROOT RECEIPT SHA256` and both analyses. Never derive the trusted
digest from the files being checked. This preserves bytes from sealing
onward. It cannot attest earlier execution, validate timing or qualify the
later release. Preserve the qualified session and build evidence separately.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def _snapshot(root):
    root = root.resolve(strict=True)

    def read(name):
        path = root / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"missing or linked collector file {name}")
        return path.read_bytes()

    collection = sha256(read("collection.json")).hexdigest()
    completed = read("completed.json")
    done = json.loads(completed)
    if (done.get("collection") != collection or type(done.get("end")) is not int
            or type(done.get("failures")) is not int or done["failures"] < 0):
        raise ValueError("invalid collector completion")
    lanes = [f"lane-{i}.jsonl" for i in range(3)]
    if {p.name for p in root.glob("lane-*.jsonl")} != set(lanes):
        raise ValueError("unexpected lane inventory")
    logs = []
    for name in lanes:
        blob = read(name)
        if not blob.endswith(b"\n"):
            raise ValueError(f"incomplete log {name}")
        logs.append(sha256(blob).hexdigest())
    jobs = {arm: [sha256(read(prefix + arm + "/data/job.json")).hexdigest()
                  for prefix in ("", "repeat-1/", "repeat-2/", "repeat-3/")]
            for arm in ("reference", "candidate")}
    return dict(schema="paired-cpu-collector-v1", collection=collection,
                completed=sha256(completed).hexdigest(), lanes=logs, jobs=jobs)


def _encode(record):
    return (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()


def seal(root, receipt):
    if receipt.resolve().is_relative_to(root.resolve()):
        raise ValueError("keep the receipt outside the collector directory")
    record = _snapshot(root)
    data = _encode(record)
    with receipt.open("xb") as stream:
        stream.write(data)
    return sha256(data).hexdigest()


def verify(root, receipt, expected):
    if receipt.is_symlink() or not receipt.is_file():
        raise ValueError("missing or linked receipt")
    data = receipt.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("receipt differs from independent digest")
    record = _snapshot(root)
    if _encode(record) != data:
        raise ValueError("changed collector bytes")
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    for name in ("seal", "verify"):
        cmd = commands.add_parser(name)
        cmd.add_argument("root", type=Path)
        cmd.add_argument("receipt", type=Path)
        if name == "verify":
            cmd.add_argument("sha256")
    args = parser.parse_args(argv)
    if args.command == "seal":
        print(seal(args.root, args.receipt))
    else:
        verify(args.root, args.receipt, args.sha256)


if __name__ == "__main__":
    main()
