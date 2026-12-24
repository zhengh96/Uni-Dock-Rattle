"""Synthetic Bazel execution records for the release verifier's failure modes."""
import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest


def blob(path, data):
    return dict(path=path, digest=dict(hashFunctionName="SHA-256", hash=hashlib.sha256(data).hexdigest()))


@pytest.fixture
def build(tmp_path):
    root = tmp_path / "source"
    execroot = tmp_path / "cache/execroot/_main"
    out = tmp_path / "capture"
    out.mkdir()
    prefix = "bazel-out/k8-fastbuild/bin/"
    compiler = blob(prefix + "external/rattle+/rattle", b"fixed compiler")
    compiler["isTool"] = True
    actions = []

    def write(base, path, data):
        dest = base / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(data)
        return blob(path, data)

    def step(kind, inputs, name, target="gaussian:gaussian"):
        output = write(execroot, prefix + name, name.encode())
        cmd = [compiler["path"], kind.lower(), "--output", output["path"]]
        cmd.extend(["--crate-name", target.split(":")[1]])
        if kind in {"Contracts", "Theorem"}:
            for record in inputs:
                if record["path"].endswith(".contracts"):
                    cmd.extend(["--contracts", record["path"]])
            if kind == "Theorem" and target == "physics:physics":
                cmd.extend(["--antt", "Operators.antt=physics/proofs/Operators.antt"])
            if kind == "Theorem" and target == "kernel:contact":
                cmd.extend(["--antt", "Invariants.antt=kernel/proofs/Invariants.antt"])
            cmd.extend(["--antt", "Lib.antt=" + inputs[-1]["path"], "--untracked", inputs[0]["path"]])
        if kind == "Bodies":
            cmd.extend(["--export-output", output["path"].removesuffix(".rtb") + ".rtg", inputs[0]["path"]])
        if kind == "Typing":
            for record in inputs[1:]:
                cmd.extend(["--contracts", record["path"]])
            cmd.append(inputs[0]["path"])
        if kind == "Verdict":
            cmd.extend(["-O3", "--no-fallback", "--whole-program"])
            for item in inputs:
                if item["path"].endswith(".rtb"):
                    cmd.extend(["--bodies", item["path"]])
            cmd.extend(item["path"] for item in inputs if item["path"].endswith(".typing"))
            published = execroot / output["path"].removesuffix(".verdict")
            published.write_bytes(name.encode())
            published.chmod(0o755)
        actions.append(dict(mnemonic="Rattle" + kind, commandArgs=cmd,
                            targetLabel="@@//" + target, inputs=deepcopy([compiler, *inputs]),
                            actualOutputs=[output], status="", exitCode=0, cacheHit=False))
        return output

    src, specs, proof = (write(root, "gaussian/" + name, name.encode()) for name in
                         ("src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt"))
    contract = step("Contracts", [src, specs], "gaussian/gaussian.contracts")
    theorem = step("Theorem", [src, contract, proof], "gaussian/gaussian.theorem")
    typing = step("Typing", [theorem], "gaussian/gaussian.typing")
    gaussian = step("Bodies", [src], "gaussian/gaussian.rtb")
    target = "kernel:contact"
    lib, spec, rules = (write(root, "kernel/" + name, ("kernel/" + name).encode()) for name in
                        ("src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt"))
    contact = step("Bodies", [lib], "kernel/contact.rtb", target)
    defs = step("Contracts", [lib, spec], "kernel/contact.contracts", target)
    invariant = write(root, "kernel/proofs/Invariants.antt", b"synthetic loop")
    proved = step("Theorem", [lib, defs, invariant, rules], "kernel/contact.theorem", target)
    typed = step("Typing", [proved], "kernel/contact.typing", target)
    main, extra, spec, rules = (write(root, "physics/" + name, name.encode()) for name in
                               ("src/lib.rt", "src/vina.rs", "specs/Lib.antt", "proofs/Lib.antt"))
    target = "physics:physics"
    physical = step("Bodies", [main, extra], "physics/physics.rtb", target)
    definitions = step("Contracts", [main, extra, contract, defs, spec], "physics/physics.contracts", target)
    ops = write(root, "physics/proofs/Operators.antt", b"shared rounding rules")
    result = step("Theorem", [main, extra, contract, defs, definitions, ops, rules], "physics/physics.theorem", target)
    checked = step("Typing", [result, contract, defs], "physics/physics.typing", target)
    combined = [gaussian, physical, contact, checked, typed, typing]
    for name in ("numeric/numeric_probe", "fixed/fixed_probe", "enum_probe/enum_probe",
                 "anchor_probe/anchor_probe", "projection_probe/projection_probe"):
        step("Verdict", combined, name + ".verdict", name.replace("/", ":"))
    step("Verdict", [contact, typed], "probe/contact_probe.verdict", "probe:contact_probe")
    step("Verdict", [gaussian, typing], "pair_probe/pair_probe.verdict", "pair_probe:pair_probe")
    step("Verdict", combined, "dock/dock.verdict", "dock:dock")
    return root, execroot, out, compiler["digest"]["hash"], actions


def collect(build, *, release=False):
    from scripts.native_actions import capture
    root, execroot, out, compiler, actions = build
    (out / "actions.json").write_text("".join(json.dumps(a) for a in actions))
    return capture(root, execroot, out, compiler, release=release)


def test_only_this_build_supplies_the_program_and_typing_witness(build):
    root, _, out, _, _ = build
    old = root / "bazel-bin/dock/dock"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"other command")
    hashes = collect(build)
    assert (out / "dock").read_bytes() == b"dock/dock.verdict"
    assert hashes["dock/dock.verdict"] == hashes["dock/dock"]
    assert (out / "gaussian.typing").read_bytes() == b"gaussian/gaussian.typing"
    for name in ("gaussian.rtb", "physics.rtb", "physics.contracts", "physics.theorem", "physics.typing"):
        assert (out / name).read_bytes() == (name.split(".")[0] + "/" + name).encode()


@pytest.mark.parametrize("fault", [
    "missing", "cached", "compiler", "command", "contract", "proof", "source", "specs",
    "theorem", "probe", "dock", "wrong_directory", "file", "publish", "escape", "duplicate",
])
def test_wrong_provenance_stops_capture(build, fault):
    root, execroot, out, _, actions = build
    contract, theorem, typing, *_, probe, dock = actions
    if fault == "missing":
        actions.pop()
    if fault == "cached":
        contract["cacheHit"] = True
    if fault == "compiler":
        typing["inputs"][0] = blob(typing["commandArgs"][0], b"unexpected")
    if fault == "command":
        dock["commandArgs"][0] = "another/rattle"
    if fault in {"source", "specs", "proof"}:
        name = {"source":"src/lib.rt", "specs":"specs/Lib.antt", "proof":"proofs/Lib.antt"}[fault]
        (root / "gaussian" / name).write_bytes(b"changed source")
    if fault == "contract":
        theorem["inputs"].pop(2)
    if fault == "theorem":
        typing["inputs"].pop()
    if fault == "probe":
        probe["inputs"].pop()
    if fault == "dock":
        dock["inputs"].pop()
    if fault in {"wrong_directory", "escape"}:
        dock["actualOutputs"][0]["path"] = ("bazel-out/k8-fastbuild/bin/fake/dock.verdict"
                                               if fault == "wrong_directory" else "../dock.verdict")
    if fault in {"file", "publish"}:
        path = execroot / dock["actualOutputs"][0]["path"]
        (path if fault == "file" else path.with_suffix("")).write_bytes(b"replaced")
    if fault == "duplicate":
        dock["actualOutputs"].append(blob(dock["actualOutputs"][0]["path"], b"decoy"))
    with pytest.raises(ValueError):
        collect(build)


@pytest.mark.parametrize("fault", [
    "command", "output", "two_outputs", "tool", "unused_root", "wrong_spec", "orphan_contract",
    "orphan_proof", "orphan_theorem", "orphan_typing", "option_value", "twice", "wrong_crate",
])
def test_every_proof_edge_has_to_be_consumed_in_the_right_role(build, fault):
    contract, theorem, typing, *_, probe, dock = build[-1]
    cmd = dock["commandArgs"]
    if fault == "command":
        cmd[1] = "object"
        cmd[-2:-2] = ["--processor", "verdict"]
    if fault == "output":
        cmd[3] += ".other"
    if fault == "two_outputs":
        cmd.extend(["--output", cmd[3]])
    if fault == "tool":
        dock["inputs"][0]["isTool"] = False
    if fault == "unused_root":
        contract["commandArgs"][-1] = "other/src/lib.rt"
    if fault == "wrong_spec":
        contract["commandArgs"][-3] = "Other.antt=gaussian/specs/Lib.antt"
    if fault == "orphan_contract":
        args = theorem["commandArgs"]
        args[args.index("--contracts")] = "--interface"
    if fault == "orphan_proof":
        theorem["commandArgs"][-3] = "Lib.antt=other/proofs/Lib.antt"
    if fault == "orphan_theorem":
        typing["commandArgs"].pop()
    if fault == "orphan_typing":
        cmd.pop()
    if fault == "option_value":
        cmd.insert(-1, "--bodies")
    if fault == "twice":
        cmd.append(cmd[-1])
    if fault == "wrong_crate":
        cmd[cmd.index("--crate-name")+1] = "other"
    with pytest.raises(ValueError):
        collect(build)


@pytest.mark.parametrize("fault", [
    "unused_rules", "missing_rules", "missing_physics", "stale_rust_module", "wrong_proof", "decoy_contract",
    "missing_gaussian_input", "missing_typing", "missing_body", "body_source",
    "typing_command", "omitted_body", "wrong_body_kind", "duplicate_body",
    "gaussian_verdict", "gaussian_body", "projection", "altered_bytes",
])
def test_live_physics_and_gaussian_sources_must_reach_both_sides_of_verdict(build, fault):
    root, execroot, _, _, actions = build
    gaussian = actions[3]
    body, contract, theorem, typing = [a for a in actions if a["targetLabel"] == "@@//physics:physics"]
    probe, dock = actions[-2:]

    def omit(action, flag, suffix):
        args = action["commandArgs"]
        i = next(i for i, path in enumerate(args) if path.endswith(suffix))
        assert args[i-1] == flag
        del args[i-1:i+1]

    if fault == "unused_rules":
        omit(theorem, "--antt", "Operators.antt")
    if fault == "missing_rules":
        theorem["inputs"] = [row for row in theorem["inputs"] if not row["path"].endswith("/Operators.antt")]
    if fault == "missing_physics":
        actions.remove(theorem)
    if fault == "stale_rust_module":
        (root / "physics/src/vina.rs").write_bytes(b"changed")
    if fault == "wrong_proof":
        theorem["commandArgs"][-3] = "Lib.antt=physics/specs/Lib.antt"
    if fault == "decoy_contract":
        omit(theorem, "--contracts", "physics.contracts")
    if fault == "missing_gaussian_input":
        omit(contract, "--contracts", "gaussian.contracts")
    if fault == "missing_typing":
        actions.remove(typing)
    if fault == "missing_body":
        actions.remove(body)
    if fault == "body_source":
        body["inputs"].pop()
    if fault == "typing_command":
        omit(typing, "--contracts", "gaussian.contracts")
    if fault == "omitted_body":
        omit(dock, "--bodies", "physics.rtb")
    if fault == "wrong_body_kind":
        i = dock["commandArgs"].index(body["actualOutputs"][0]["path"])
        dock["commandArgs"][i-1] = "--interface"
    if fault == "duplicate_body":
        dock["commandArgs"].extend(["--bodies", body["actualOutputs"][0]["path"]])
    if fault == "gaussian_verdict":
        omit(probe, "--bodies", "gaussian.rtb")
    if fault == "gaussian_body":
        gaussian["commandArgs"][-1] = "decoy/src/lib.rt"
    if fault == "projection":
        dock["inputs"][2]["digest"]["hash"] = "a" * 64
    if fault == "altered_bytes":
        (execroot / body["actualOutputs"][0]["path"]).write_bytes(b"other implementation")
    with pytest.raises(ValueError):
        collect(build)


@pytest.mark.parametrize("release", [False, True])
def test_contact_capture_includes_the_checked_library_but_pair_probe_is_independent(build, release):
    files = collect(build, release=release)
    assert ("projection_probe/projection_probe.verdict" in files) is release
    for ext in ("rtb", "contracts", "theorem", "typing"):
        name = "contact." + ext
        content = (build[2] / name).read_bytes()
        assert content == ("kernel/" + name).encode()
        assert files["kernel/" + name] == hashlib.sha256(content).hexdigest()


def action(build, target, kind):
    return next(row for row in build[-1] if row["targetLabel"] == "@@//" + target
                and row["mnemonic"] == "Rattle" + kind)


@pytest.mark.parametrize("kind", ["Bodies", "Contracts", "Theorem", "Typing"])
def test_contact_producers_must_be_present_even_for_nonrelease_dock(build, kind):
    build[-1].remove(action(build, "kernel:contact", kind))
    with pytest.raises(ValueError):
        collect(build)


@pytest.mark.parametrize("path", ["src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "proofs/Invariants.antt"])
def test_contact_inputs_must_match_the_live_tree(build, path):
    (build[0] / "kernel" / path).write_bytes(b"changed after build")
    with pytest.raises(ValueError):
        collect(build)


@pytest.mark.parametrize("kind", ["Bodies", "Contracts", "Theorem", "Typing"])
def test_contact_inputs_must_be_used_in_their_declared_roles(build, kind):
    args = action(build, "kernel:contact", kind)["commandArgs"]
    if kind == "Bodies":
        args[-1] = "contact/src/lib.rt"
    elif kind in {"Contracts", "Theorem"}:
        i = args.index("--antt") + 1
        args[i] = "Other.antt=" + args[i].split("=", 1)[1]
    else:
        args.insert(-1, "--interface")
    with pytest.raises(ValueError):
        collect(build)


@pytest.mark.parametrize("target,kind,ext", [
    ("kernel:contact", "Theorem", "contracts"),
    ("kernel:contact", "Typing", "theorem"),
    *(("physics:physics", k, "contracts") for k in ("Contracts", "Theorem", "Typing")),
    *((t, "Verdict", e) for t in ("dock:dock", "probe:contact_probe", "numeric:numeric_probe",
                                  "fixed:fixed_probe", "enum_probe:enum_probe", "anchor_probe:anchor_probe",
                                  "projection_probe:projection_probe")
      for e in ("rtb", "typing")),
])
@pytest.mark.parametrize("fault", ["omit", "unused", "same_bytes_other_path", "different_digest"])
def test_contact_edges_bind_both_the_file_and_the_argument(build, target, kind, ext, fault):
    row = action(build, target, kind)
    record = next(r for r in row["inputs"] if r["path"].endswith("/kernel/contact." + ext))
    args = row["commandArgs"]
    i = args.index(record["path"])
    if fault in {"omit", "unused"}:
        flag = {"rtb": "--bodies", "contracts": "--contracts"}.get(ext)
        if flag:
            assert args[i - 1] == flag
            del args[i - 1:i + 1]
        else:
            del args[i]
        if fault == "omit":
            row["inputs"].remove(record)
    elif fault == "same_bytes_other_path":
        args[i] = record["path"] = record["path"].replace("/kernel/", "/other/")
    else:
        record["digest"]["hash"] = "a" * 64
    with pytest.raises(ValueError):
        collect(build, release=True)
