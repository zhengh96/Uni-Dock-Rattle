"""Bind private Bazel execution outputs to the same cold proof actions."""
from pathlib import Path
import re
import shutil

from bench.coverage_samples import _actions
from bench.run import digest


def _step(actions, target, action, name):
    inputs, outputs = actions.get((target, "Rattle" + action), (set(), set()))
    matches = [(path, sha) for path, sha in outputs
               if re.fullmatch(r"bazel-out/[\w.+-]+/bin/" + re.escape(name), path)]
    if len(matches) != 1:
        raise ValueError(f"missing or ambiguous {action} output for {name}")
    return inputs, matches[0]


def _copy(execroot, dest, record):
    path, expected = record
    source = execroot / path
    if (not source.is_file() or not source.stat().st_size
            or not source.resolve().is_relative_to(execroot.resolve())):
        raise ValueError(f"missing or external build output {path}")
    shutil.copy2(source, dest)
    if digest(dest) != expected:
        raise ValueError(f"build output disagrees with action for {path}")
    return expected


def capture(root, execroot, out, compiler, *, release):
    actions = _actions((out / "actions.json").read_bytes(), compiler=compiler)
    files = {}

    def library(target, dependencies):
        package, crate = target.removeprefix("//").split(":")

        def inputs(folder):
            return {(str(p.relative_to(root)), digest(p))
                    for p in (root / package / folder).rglob("*") if p.is_file()}

        source, specs, proofs = map(inputs, ("src", "specs", "proofs"))
        if not all((source, specs, proofs)):
            raise ValueError(f"missing {crate} sources, specifications or proofs")

        def verify(action, suffix, required):
            name = f"{package}/{crate}.{suffix}"
            provided, output = _step(actions, target, action, name)
            if not required <= provided:
                raise ValueError(f"disconnected {crate} {action}")
            files[name] = _copy(execroot, out / Path(name).name, output)
            return output

        body = verify("Bodies", "rtb", source)
        contract = verify("Contracts", "contracts", source | specs | dependencies)
        theorem = verify("Theorem", "theorem", source | proofs | dependencies | {contract})
        typing = verify("Typing", "typing", dependencies | {theorem})
        return contract, {body, typing}

    gaussian_contract, gaussian = library("//gaussian:gaussian", set())
    contact_contract, contact = library("//kernel:contact", set())
    _, physics = library("//physics:physics", {gaussian_contract, contact_contract})
    programs = ["pair_probe/pair_probe", "dock/dock"]
    if release:
        programs.extend(("numeric/numeric_probe", "probe/contact_probe", "fixed/fixed_probe",
                         "enum_probe/enum_probe", "anchor_probe/anchor_probe",
                         "projection_probe/projection_probe"))
    for name in programs:
        package, binary = name.split("/")
        provided, output = _step(actions, f"//{package}:{binary}", "Verdict", name + ".verdict")
        if package != "probe" and not gaussian <= provided:
            raise ValueError(f"missing Gaussian typing or body for {binary}")
        if package != "pair_probe" and not contact <= provided:
            raise ValueError(f"missing contact typing or body for {binary}")
        if package in {"dock", "numeric", "fixed", "enum_probe", "anchor_probe", "projection_probe"} and not physics <= provided:
            raise ValueError(f"missing physics typing or body for {binary}")
        files[name + ".verdict"] = _copy(execroot, out / (binary + ".verdict"), output)
        produced = output[0].removesuffix(".verdict")
        files[name] = _copy(execroot, out / binary, (produced, output[1]))
    return files
