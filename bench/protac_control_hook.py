"""Observe Python returns while the original fixture still owns its temporary files."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest

ROOT = Path.cwd()
OUT = Path(os.environ["PROTAC_CONTROL"])
TEST = ROOT/"tests/test_protac_docking.py"
POST = ROOT/"examples/protac_docking/run_protac_docking.py"


def _record(event, **fields):
    with (OUT/"events.jsonl").open("a") as log:
        print(json.dumps(dict(event=event, **fields), sort_keys=True), file=log)


def _count(path):
    target = OUT/Path(path).name
    shutil.copyfile(path, target)
    db = sqlite3.connect(target.as_uri()+"?mode=ro", uri=True)
    try:
        return db.execute("SELECT COUNT(*) FROM ud2_atom_props").fetchone()[0]
    finally:
        db.close()


def _observe(frame, event, result):
    if event != "return" or result is None:
        return
    code = frame.f_code
    if code is subprocess.run.__code__ and frame.f_back.f_code.co_name == "docked_output":
        parent = frame.f_back
        if (Path(parent.f_code.co_filename) != TEST
                or result.args != [sys.executable, "-c", parent.f_locals["script"]]):
            raise ValueError("changed child command")
        (OUT/"child.py").write_text(result.args[2])
        (OUT/"child.stdout").write_text(result.stdout)
        (OUT/"child.stderr").write_text(result.stderr)
        _record("child", pid=frame.f_locals["process"].pid, code=result.returncode)
    elif code.co_name == "docked_output" and Path(code.co_filename) == TEST:
        fields = frame.f_locals
        shutil.copyfile(result[0], OUT/"engine.sdf")
        _record("docking", ligand=_count(fields["lig_dms"]), receptor=_count(fields["rec_dms"]),
                sdf=result[0], processing=sys.modules["unidock_processing"].__file__)
    elif code.co_name == "postprocess" and Path(code.co_filename) == POST:
        fields = frame.f_locals
        caller = frame.f_back
        if (Path(caller.f_code.co_filename) != TEST or caller.f_code.co_name != "test_postprocess_full"
                or fields["poses"] is not caller.f_locals["poses"]):
            raise ValueError("unexpected postprocessing caller")
        files = sorted(x.name for x in Path(fields["poses_dir"]).iterdir())
        _record("postprocess", dump_all=fields["dump_all"], files=files, sdf=caller.f_locals["sdf_path"],
                coords=[len(x["coords"]) for x in fields["poses"]],
                atoms=[mol.GetNumAtoms() for mol in result],
                pipeline=sys.modules["pipeline"].__file__, version=sys.modules["pipeline"].__version__)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item):
    if sys.getprofile() is not None:
        raise ValueError("a profile callback is already installed")
    sys.setprofile(_observe)
    try:
        yield
    finally:
        sys.setprofile(None)
