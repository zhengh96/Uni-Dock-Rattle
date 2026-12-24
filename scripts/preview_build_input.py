"""Review or stage only the project inputs to the pinned native Bazel targets."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import stat
import sys


ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    "dock": ["//dock:dock"],
    "release-programs": [
        "//gaussian:gaussian", "//pair_probe:pair_probe", "//dock:dock",
        "//probe:contact_probe", "//numeric:numeric_probe", "//fixed:fixed_probe",
        "//enum_probe:enum_probe", "//anchor_probe:anchor_probe",
        "//projection_probe:projection_probe",
    ],
}
# Hash of the sorted path-to-SHA256 map of the Bazel descriptors. Changes
# require review of the dependency closure before a new manifest can be made.
DESCRIPTORS = {
    "dock": "7f47cbe8f3dbba4f9087d1d26063e3b0a3094b8223af263c18a140cdd5287600",
    "release-programs": "238edea3cda5f13e1d82f63cc98ed63fcec533b73d951116d12b8ab5db15e613",
}
EXTERNAL = {
    "bazel": "9.3.1",
    "rattle": "3237c1496bb7566637d2bacf51c67d8c984d4e56",
    "module": "../toolchain/rattle",
    "compiler": "@rattle//:bootstrapped",
    "target": "x86_64-linux",
    "rules_rust": "0.74.0",
    "rust": "nightly/2026-08-15",
}
PHYSICS = (
    "cutoff", "fixed", "forcefield", "geometry", "grid", "hydrogen", "input",
    "minimize", "objective", "pipeline", "pose", "rmsd", "score", "search",
    "topology", "torsion", "vina",
)

# Historical layouts predate the verified negative_bins loop. Their source,
# specification and call site must travel together even before manifest review.
PRE_LOOP = {
    # The original preview and EXPORT01 through EXPORT03.
    ("6538ee430894172db9d264d9bd4f09a922aeb2fef87de0df16148723731b62f6",
     "63a7e13ff237d89dafe9e9c1d1737b2722dd9c80edc87c4bee238210c6bd9c38",
     "9019fc854fce92b3678bf4c088718d8902642d149a0fad25f6700a1f945a3c53"),
    # bfc922d5 has only the single radix step in Rattle.
    ("982b9bb7fcd2f82948e0ef747b78faa156659cf524ae53ac5ce5bbe949a712aa",
     "4d6acf8811a495493c0fa420f63d1d88a28cb0ae40e7ba961ca683126460d900",
     "7d2d44be1711ffb189947fad086e1667c00f1dd48512da702d4b895fec840487"),
}


def _layout(profile):
    folders = {}
    for package in ("gaussian", "kernel", "physics"):
        folders[package] = {"src": {"lib.rt"}, "specs": {"Lib.antt"}, "proofs": {"Lib.antt"}}
    folders["kernel"]["proofs"].add("Invariants.antt")
    folders["physics"]["proofs"].add("Operators.antt")
    folders["physics"]["src"].update(f"{name}.rs" for name in PHYSICS)
    for label in TARGETS[profile]:
        package = label[2:].split(":")[0]
        if package != "gaussian":
            folders[package] = {"src": {"main.rt"}}
    if "numeric" in folders:
        folders["numeric"]["src"].add("driver.rs")
    return folders


def _directory(path, names):
    if path.is_symlink() or not path.is_dir() or {p.name for p in path.iterdir()} != names:
        raise ValueError(f"unexpected directory contents in {path.name}")


def _read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o111:
        raise ValueError(f"expected an unlinked non-executable input at {path.name}")
    return path.read_bytes()


def _snapshot(root, profile, *, closed=False):
    folders = _layout(profile)
    if root.is_symlink():
        raise ValueError("linked root")
    paths = {".bazelversion", "MODULE.bazel"}
    if closed:
        _directory(root, paths | folders.keys())
    else:
        versions = _read(root / "versions.env").decode().splitlines()
        if [v for v in versions if v.startswith("RATTLE_REV=")] != ["RATTLE_REV=" + EXTERNAL["rattle"]]:
            raise ValueError("review the changed or ambiguous Rattle revision")
    for package, required in folders.items():
        base = root / package
        if base.is_symlink() or not base.is_dir():
            raise ValueError(f"missing or linked package {package}")
        if closed:
            _directory(base, required.keys() | {"BUILD.bazel"})
        # Rattle takes src/** and AnTT files in specs, proofs and lemmas.
        # An added input must not silently disappear when making a copy.
        for name in {"BUILD", "src", "specs", "proofs", "lemmas"} - required.keys():
            if (base / name).is_symlink() or (base / name).exists():
                raise ValueError(f"unreviewed build input {package}/{name}")
        paths.add(f"{package}/BUILD.bazel")
        for name, files in required.items():
            if package == "kernel" and name == "proofs" and not (base / name / "Invariants.antt").exists():
                # Resolve a possible historical layout against all three digests below.
                files = {"Lib.antt"}
            _directory(base / name, files)
            paths.update(f"{package}/{name}/{file}" for file in files)
    data = {name: _read(root / name) for name in sorted(paths)}
    hashes = {name: sha256(raw).hexdigest() for name, raw in data.items()}
    loop = "kernel/proofs/Invariants.antt" in hashes
    kernel = (hashes["kernel/src/lib.rt"], hashes["kernel/specs/Lib.antt"],
              hashes["physics/src/cutoff.rs"])
    if loop and any(set(kernel) & set(old) for old in PRE_LOOP):
        raise ValueError("mixed contact source generations")
    if not loop and kernel not in PRE_LOOP:
        raise ValueError("wrong contact proof layout for the kernel and cutoff sources")
    descriptors = {name: value for name, value in hashes.items()
                   if name == ".bazelversion" or name.endswith(".bazel")}
    if sha256(json.dumps(descriptors, sort_keys=True).encode()).hexdigest() != DESCRIPTORS[profile]:
        raise ValueError("Bazel descriptors changed, review the selection and prerequisites")
    record = dict(schema="preview-build-input-v1", profile=profile, targets=TARGETS[profile],
                  external=EXTERNAL, sha256=hashes)
    return data, (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()


def manifest(root, profile):
    return _snapshot(root, profile)[1]


def verify(out, profile, pin):
    _directory(out, {"source", "manifest.json"})
    raw = _read(out / "manifest.json")
    if sha256(raw).hexdigest() != pin or raw != _snapshot(out / "source", profile, closed=True)[1]:
        raise ValueError("unexpected manifest or changed source")
    return pin


def stage(root, profile, out, pin):
    if out.resolve().is_relative_to(root.resolve()):
        raise ValueError("use a new directory outside the source tree")
    data, raw = _snapshot(root, profile)
    if sha256(raw).hexdigest() != pin:
        raise ValueError("inputs differ from the independently reviewed manifest")
    out.mkdir(mode=0o700)
    for name, contents in data.items():
        path = out / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(contents)
    with (out / "manifest.json").open("xb") as stream:
        stream.write(raw)
    return verify(out, profile, pin)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    for name in ("inspect", "stage", "verify"):
        sub = commands.add_parser(name)
        sub.add_argument("profile", choices=TARGETS)
        if name != "inspect":
            sub.add_argument("out", type=Path)
            sub.add_argument("manifest_sha256")
    args = parser.parse_args()
    if args.action == "inspect":
        sys.stdout.buffer.write(manifest(ROOT, args.profile))
    elif args.action == "stage":
        print(stage(ROOT, args.profile, args.out, args.manifest_sha256))
    else:
        print(verify(args.out, args.profile, args.manifest_sha256))
