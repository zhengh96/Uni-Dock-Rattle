"""Prepare or check the offline Astex 1G9V example. Never start an engine."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

import yaml
from rdkit import rdBase

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import prepare, run
from scripts import preview_real_reader as reader
from scripts.preview_user import graph, poses, require


# Reviewed input map and one-search output from the exposed EXPORT03 case.
INPUTS = {
    "grid.json": "c039714d393c2a07691dce719055b59f9b48b6ae8386a209d0a02ad8b2069e88",
    "ligand.dms": "dcf9cff424ddd832fb00a6f0a9fa096211864a088fdba9605abe9b3fa75b4052",
    "receptor.dms": "ff933688ce01d805b824022f19ef640660778b9798bf7c086092e9e248146177",
}
EXPECTED_SDF = "27ff101d8ebb183d35da7582f2744955f745fa55ee702fb28229721dee46b4fe"
SEED = 1234567


def exact_directory(root, names):
    require(root.is_dir() and root.absolute() == root.resolve(strict=True)
            and {p.name for p in root.iterdir()} == set(names), "unexpected example directory contents")


def inputs(folder):
    exact_directory(folder, INPUTS)
    files = {name: reader.regular(folder/name) for name in INPUTS}
    for name, data in files.items():
        require(sha256(data).hexdigest() == INPUTS[name], "different 1G9V input: "+name)
    return files


def configuration(files):
    config = run.config(Path("data"), SEED, grid=json.loads(files["grid.json"]))
    return yaml.safe_dump(config, sort_keys=False).encode()


def prepare_case(source, dest):
    require(dest.parent.absolute() == dest.parent.resolve(strict=True), "use a direct destination")
    require(not dest.resolve().is_relative_to(source.resolve()), "use a separate destination")
    files = inputs(source)
    records = {"data/"+k: v for k, v in files.items()}
    records["input.yaml"] = configuration(files)
    dest.mkdir(mode=0o700)
    (dest/"data").mkdir(mode=0o700)
    for name, data in records.items():
        with (dest/name).open("xb") as stream:
            stream.write(data)
    return ready(dest)


def from_archive(archive, upstream, dest):
    """Reuse the original annotation and conversion, with no crystal pose as a search input."""
    with TemporaryDirectory() as tmp, prepare.archive(archive) as z:
        center = prepare.centers(z, "Astex")["1G9V"]
        staging = Path(tmp).resolve()/"data"
        prepare.prepare_dock(z, "Astex", "1G9V", center, prepare.load_annotations(upstream), staging)
        return prepare_case(staging, dest)


def inspect(root):
    files = inputs(root/"data")
    raw = reader.regular(root/"input.yaml")
    token = sha256(configuration(files)).hexdigest()
    reader.settings(raw, token)
    return dict(schema="community-astex-v1", system="1G9V", seed=SEED, inputs=INPUTS,
                config=token, qualified=False), graph(files["ligand.dms"])


def ready(root):
    exact_directory(root, ("data", "input.yaml"))
    record, _ = inspect(root)
    return record


def check(root):
    exact_directory(root, ("data", "input.yaml", "out", "ud.log"))
    record, ligand = inspect(root)
    exact_directory(root/"out", ("ligand_1.sdf",))
    require(reader.regular(root/"ud.log") == b"CPU task screen\nout/ligand_1.sdf\n", "wrong CLI log")
    data = reader.regular(root/"out/ligand_1.sdf")
    rows = poses(data, ligand, 10)
    require(len(rows) == 10, "expected ten 1G9V poses")
    token = sha256(data).hexdigest()
    require(token == EXPECTED_SDF, "valid structure but different historical SDF bytes")
    return dict(record, count=len(rows), sdf=token, rdkit=rdBase.rdkitVersion)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True)
    for name, action, paths in (("prepare", prepare_case, ("source", "dest")),
                                ("from-archive", from_archive, ("archive", "upstream", "dest")),
                                ("ready", ready, ("root",)), ("check", check, ("root",))):
        command = actions.add_parser(name)
        command.set_defaults(action=action)
        for key in paths:
            command.add_argument(key, type=Path)
    args = vars(parser.parse_args())
    action = args.pop("action")
    try:
        record = action(**args)
    except (KeyError, OSError, ValueError, sqlite3.Error, yaml.YAMLError) as exc:
        parser.error(str(exc))
    print(json.dumps(record, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    os.umask(0o077)
    main()
