"""Rehearse the reviewed Python host subset in a fresh private directory."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET


# Review all selected bytes before changing a pin. Never derive these from the
# working tree as part of the check.
LEGACY_BASE = "c53c6cdda5fc75770c4217dc576aebbf2fe21345"
LEGACY_FILES = {
    "requirements.txt": "29f707345e3907c3b0fa2cb5daa4e60f582208032711e41f964809488776b77d",
    "ud2/__init__.py": "151ebe8822d87f6f92c37d8352081b2a3ea7d1c3bf3d72087f91767c1d9a834e",
    "ud2/batching.py": "a19875050a7acf95c11235b7b34686b9a1ab84cf3732e164c0b072628a5382a4",
    "ud2/config.py": "132104d244deb2169b34fdae9c562fb7135e4976c4438bdf81ec21086438e8a1",
    "ud2/dms.py": "9fc4507544e8a0f5cdf0f7ac051aa9e6561cfbc534f77e9c76c214c796825862",
    "ud2/forcefield.py": "3a94a40d72c48aa5a753f21f246be976663a629e5de6790329d6d47d471bd9df",
    "ud2/output.py": "9088f45795f73b940327abbecafa52ad91f9db051d31d7168458704d0315373e",
    "ud2/protocol.py": "dbba63931fe4c6d343b08a7392a24044b024a7750f4ecf0b4119acb8b7a6b85a",
    "ud2/runner.py": "57fa30735d936f3fa6268f2c354c15c4fe165bed1ea10334243c6b5a8be30a3f",
    "unidock_engine/__init__.py": "4f09808397e37fd7785e82ed80d724afff6ccc9e78b341504f14d524ccfbc887",
    "unidock_engine/api/__init__.py": "f3c766cee58ec8e2f0d81a226d6f33fcf393f6fa63150fc1012672d15d051eea",
    "unidock_engine/api/python/__init__.py": "b544ae367f649769bf33027315bf425e3e0547be9fad356bd22429b036c395a5",
    "unidock_engine/api/python/pipeline.py": "f938c56f98208c7a16a9c90c5eb238aae01eed4686b79f83c33059752f49edb9",
    "tests/test_config.py": "a75cbcb545e0e246f1b686a1302257c2e00be5e288c0b0517d3c8c44028e0731",
    "tests/test_publish_batch.py": "4625d9fe70bfa516b320d936c5f492fdb8ab4f2a026c3f05d60947874ca84a7a",
    "tests/test_stale_outputs.py": "d3144ce1ee8d44c5d11a373169514f213dc9b56c73b5bc600586242d6b0de656",
}
BASE = "adff3ebd276c8443d641923095fb668960bb581d"
FILES = {
    **LEGACY_FILES,
    "ud2/config.py": "535e6f699b3fa68ffa9ebf09f38ff588100accad9aa832f62cfa5043a9eacd67",
}
# release/open-dev-1: main package renamed to unidock_rattle 0.1.0, unidock_engine
# kept as a re-export shim, ud2 --version reports the 0.4.8 interface first.
RENAMED = "release/open-dev-1"
RENAMED_FILES = {
    **{k: v for k, v in FILES.items() if not k.startswith("unidock_engine/")},
    "ud2/cli.py": "0e3979416ec0b3a59105353aac8473e44c75e7d23f526a4672e0fddf95dc8f4c",
    "unidock_rattle/__init__.py": "ca3d04c80d2638b4374b544298d0a91ae9104728905727d590b4754bcad9014d",
    "unidock_rattle/api/__init__.py": "f3c766cee58ec8e2f0d81a226d6f33fcf393f6fa63150fc1012672d15d051eea",
    "unidock_rattle/api/python/__init__.py": "b544ae367f649769bf33027315bf425e3e0547be9fad356bd22429b036c395a5",
    "unidock_rattle/api/python/pipeline.py": "7686bfe69d21b791e16e42ff78f644254a1ce07ddc68fdaeab0efad40a63702e",
    "unidock_engine/__init__.py": "ba26836b3dd4282ec3b2ad1b2a44e684d953c0bce15492ffa18cb37c91bcab28",
    "unidock_engine/api/__init__.py": "bdfdb7dce424491233e99df6ddf250204409618bbaab06f4b60d37c55918a438",
    "unidock_engine/api/python/__init__.py": "02f476e3dcb35221887e29b41f7d1ed08635cee7a24d8b14635d0ce28fc20e06",
    "unidock_engine/api/python/pipeline.py": "4de5301d514d0f5a24a057e93a884bd5c77c5e80c7d3cada4234a4ee270fdf3c",
    "tests/test_config.py": "476b111dee2b6be3b59f1b8e08aa10e8b2f54fad35f018b9a6f4e5e632be4c38",
}
RELEASE = "release/thorough"
RELEASE_FILES = {
    **RENAMED_FILES,
    "ud2/cli.py": "35229b4d569d524c6af98e824f5a672c24cc0a0a81a8c721768718212374c190",
}
REVIEWS = {LEGACY_BASE: LEGACY_FILES, BASE: FILES, RENAMED: RENAMED_FILES, RELEASE: RELEASE_FILES}
EXPECTED = {
    "tests.test_config::test_cpu_limit_respects_both_online_and_affinity",
    "tests.test_config::test_different_entrypoint_presets_and_constraints",
    "tests.test_config::test_task_overrides",
    "tests.test_config::test_empty_selection_requires_an_explicit_zero_count",
    "tests.test_config::test_bias_block_overrides_alias",
    *(f"tests.test_config::test_invalid_settings_fail_before_execution[advanced{i}]" for i in range(4)),
    *("tests.test_stale_outputs::test_reduced_batch_count_never_mixes_or_overwrites_prior_results"
      f"[{case}]" for case in ("2-False", "12-True")),
    "tests.test_stale_outputs::test_rerun_preserves_other_stems_and_can_emit_a_zero_pose_file",
    "tests.test_stale_outputs::test_rerun_replaces_equal_size_records",
    "tests.test_stale_outputs::test_failed_rerun_keeps_previous_record",
    "tests.test_publish_batch::test_directory_at_last_destination_preserves_earlier_files",
    *(f"tests.test_publish_batch::test_replace_failure_restores_original_entries[{case}]"
      for case in ("None", "0", "1", "2")),
    "tests.test_publish_batch::test_an_existing_link_is_replaced_without_touching_its_target",
    "tests.test_publish_batch::test_failed_restore_retains_original_and_continues_rollback",
    "tests.test_publish_batch::test_snapshot_error_does_not_replace_outputs",
    *(f"tests.test_publish_batch::test_error_reported_after_rename[{case}]"
      for case in ("regular", "new", "linked", "relative")),
    "tests.test_publish_batch::test_single_output_does_not_replace_a_fifo",
}


def selected(root, *, reviewed_at=RELEASE):
    data = {}
    for name, digest in REVIEWS[reviewed_at].items():
        path = root / name
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f"expected an unlinked regular file for {name}")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"unreviewed bytes in {name}")
        data[name] = raw
    return data


def verify(root, *, reviewed_at=RELEASE):
    files = selected(root, reviewed_at=reviewed_at)
    allowed = {root / name for name in files}
    allowed.update(parent for name in files for parent in (root / name).parents)
    if any(path not in allowed for path in root.rglob("*")):
        raise ValueError("unlisted entry in staged source")


def results(path):
    cases = ET.parse(path).findall(".//testcase")
    names = [f"{case.get('classname')}::{case.get('name')}" for case in cases]
    if (set(names) != EXPECTED or len(names) != len(EXPECTED)
            or any(case.find(tag) is not None for case in cases for tag in ("failure", "error", "skipped"))):
        raise ValueError("expected every reviewed test to pass exactly once")
    return sorted(names)


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def run(root, dest, *, reviewed_at=RELEASE):
    root, dest = root.resolve(strict=True), dest.absolute()
    if dest.resolve().is_relative_to(root):
        raise ValueError("use an output directory outside the input tree")
    dest.mkdir(mode=0o700)
    dest = dest.resolve()
    source = dest / "source"
    for name, raw in selected(root, reviewed_at=reviewed_at).items():
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    verify(source, reviewed_at=reviewed_at)
    save(dest / "manifest.json", REVIEWS[reviewed_at])

    tmp = dest / "tmp"
    tmp.mkdir()
    env = {key: os.environ[key] for key in ("PATH", "LD_LIBRARY_PATH") if key in os.environ}
    env.update(HOME=str(tmp), TMPDIR=str(tmp), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    command = [
        sys.executable, "-I", "-B", "-c",
        "import sys, pytest; sys.path.insert(0, '.'); sys.exit(pytest.main())",
        "-c", os.devnull, "--rootdir=.", "--noconftest", "-p", "no:cacheprovider",
        "-q", "--junitxml=../pytest.xml", "tests/test_config.py", "tests/test_stale_outputs.py",
        "tests/test_publish_batch.py",
    ]
    start = datetime.now(timezone.utc)
    with (dest / "pytest.log").open("xb") as log:
        proc = subprocess.run(command, cwd=source, stdout=log, stderr=subprocess.STDOUT,
                              env=env, timeout=60)
    save(dest / "run.json", dict(command=command, started_utc=start.isoformat(),
                                 finished_utc=datetime.now(timezone.utc).isoformat(),
                                 python=sys.version, returncode=proc.returncode, reviewed_at=reviewed_at,
                                 driver=sha256(Path(__file__).read_bytes()).hexdigest()))
    proc.check_returncode()
    verify(source, reviewed_at=reviewed_at)
    tests = results(dest / "pytest.xml")
    hashes = {name: sha256((dest / name).read_bytes()).hexdigest()
              for name in ("manifest.json", "run.json", "pytest.xml", "pytest.log")}
    save(dest / "passed.json", dict(tests=tests, sha256=hashes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--reviewed-at", choices=REVIEWS, default=RELEASE)
    args = parser.parse_args()
    run(args.root, args.dest, reviewed_at=args.reviewed_at)
    print(sha256((args.dest / "passed.json").read_bytes()).hexdigest())
