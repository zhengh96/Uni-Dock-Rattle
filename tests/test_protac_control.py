"""Synthetic records check discrimination, not the upstream outcome."""
from copy import deepcopy

import pytest

from bench.protac_control import classify, loaded
from bench.protac_control_build import shared_objects


XML = """<testsuites><testsuite tests="1" failures="1" errors="0" skipped="0">
<testcase classname="tests.test_protac_docking.TestPostProcessing" name="test_postprocess_full">
<failure>tests/test_protac_docking.py:355: AssertionError
  assert os.path.isfile(protac_sdf)</failure></testcase></testsuite></testsuites>"""
EVENTS = [
    dict(event="child", pid=100, code=0),
    dict(event="docking", ligand=900, receptor=1744, sdf="test.sdf"),
    dict(event="postprocess", dump_all=False, coords=[393], atoms=[131],
         files=["receptor_brd4.pdb"], sdf="test.sdf"),
]


def test_only_the_default_export_assertion_is_reproduced():
    assert classify(EVENTS, XML, 1) == "missing-export"
    for old, new in [("355", "344"), ("AssertionError", "ImportError"),
                     ("test_postprocess_full", "other"), ("tests=\"1\"", "tests=\"2\""),
                     ("isfile(protac_sdf)", "isfile(vhl_pdb)")]:
        with pytest.raises(ValueError):
            classify(EVENTS, XML.replace(old, new), 1)
    for bad in (EVENTS[1:], EVENTS + EVENTS, EVENTS[::-1]):
        with pytest.raises(ValueError):
            classify(bad, XML, 1)
    with pytest.raises(ValueError):
        classify(EVENTS, XML, 0)


@pytest.mark.parametrize("index,field,value", [
    (0, "code", 1), (1, "ligand", 131), (1, "receptor", 0),
    (2, "sdf", "another.sdf"), (2, "dump_all", True), (2, "dump_all", 0),
    (2, "coords", []), (2, "coords", [393, 393]), (2, "atoms", [130]),
    (2, "files", ["docked_protac_all.sdf"]),
])
def test_wrong_evidence_rejected(index, field, value):
    rows = deepcopy(EVENTS)
    rows[index][field] = value
    with pytest.raises(ValueError):
        classify(rows, XML, 1)


def test_loader_must_initialize_only_the_declared_extension():
    path = "/control/pipeline.cpython-310-x86_64-linux-gnu.so"
    event = f"  100:\tcalling init: {path}\n"
    loaded(event, path, 100)
    for wrong in ("", event.replace("100", "101"), event.replace("control", "other"),
                  event + event.replace("control", "other")):
        with pytest.raises(ValueError):
            loaded(wrong, path, 100)


def test_link_inputs_agree_except_the_two_entry_points():
    api = "api/python/CMakeFiles/pipeline.dir/pipeline.cpp.o"
    cli = "bin/CMakeFiles/ud2.dir/unidock/main.cpp.o"
    core = "src/CMakeFiles/ud_lib.dir/cpu/search.cpp.o"
    data = (f"build api/python/pipeline.cpython-312.so: API {core} {api} | dep\n"
            f"build bin/ud2: CLI {cli} {core} | dep\n")
    assert shared_objects(data) == [core]
    for bad in (data.replace(core, "other.o", 1), data.replace(api, cli),
                data.replace(core, f"{core} {core}"), data+data):
        with pytest.raises(ValueError):
            shared_objects(bad)
