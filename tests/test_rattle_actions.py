"""Shapes from Bazel aquery on fbfc92d. These synthetic statuses prove no build."""
import json

import pytest

from bench.coverage_samples import _actions


def theorem(label, *args):
    name = label.split(":")[-1]
    options = list(args)
    output = options.pop() if options and options[-1].endswith("theorem") else name + ".theorem"
    sha = dict(hash="c" * 64, hashFunctionName="SHA-256")
    cmd = ["rattle", "theorem", "--crate-name", name.split(".")[0], "--output", output, *options]
    return dict(mnemonic="RattleTheorem", commandArgs=cmd,
                targetLabel=label, status="", exitCode=0, cacheHit=False,
                inputs=[dict(path="rattle", isTool=True, digest=sha)],
                actualOutputs=[dict(path=output, digest=sha)])


def parse(*actions):
    return _actions(b"\n".join(json.dumps(a).encode() for a in actions))


def test_distinct_test_theorems_cannot_satisfy_production_evidence():
    first = theorem("//gaussian:gaussian.tests", "--tests", "gaussian.tests.theorem")
    second = theorem("//gaussian:gaussian.tests", "--tests", "gaussian.tests.linked-theorem")
    assert ("//gaussian:gaussian", "RattleTheorem") not in parse(first, second)
    with pytest.raises(ValueError):
        parse(first, first)
    with pytest.raises(ValueError):
        parse(first, dict(second, exitCode=1))


def test_pinned_library_selection_is_never_a_project_exemption():
    modules = ["any-outline-unproved", "mem-unproved", "object-unproved", "slice-disjoint-unproved"]
    args = [arg for name in modules for arg in ("--unproved-module", name)]
    core = theorem("@@rattle+//library/core:core", *args)
    assert ("//gaussian:gaussian", "RattleTheorem") not in parse(core)
    for name in ("//gaussian:gaussian", "//dock:dock", "//library/core:core",
                 "@@other+//library/core:core", "@@rattle+//library/alloc:alloc"):
        with pytest.raises(ValueError):
            parse(theorem(name, *args))
    for tail in (["--unproved-module", "one-more"], ["--unproved"], ["--axiom", "Prim.Axiom.ac"]):
        with pytest.raises(ValueError):
            parse(theorem(core["targetLabel"], *args, *tail))
    with pytest.raises(ValueError):
        parse(dict(core, mnemonic="RattleVerdict", commandArgs=[
            "rattle", "verdict", "--whole-program", "--no-fallback", *args]))


@pytest.mark.parametrize("arg", ["--unproved-module=extra", "--axiom=ext", "--tests"])
def test_project_theorem_cannot_use_a_test_or_an_exemption(arg):
    with pytest.raises(ValueError):
        parse(theorem("//gaussian:gaussian", arg))
