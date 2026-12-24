"""Synthetic ELF and sampler fixtures exercise accounting, never docking evidence."""
from copy import deepcopy
from hashlib import sha256
import json
import struct
import subprocess
import sys

import pytest

from bench import coverage_samples as coverage


def put(path, data):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    path.write_bytes(raw)
    return {"path": path.name, "sha256": sha256(raw).hexdigest()}


def fixture(tmp_path, symbol="gaussian::gaussian_pair"):
    # A single file-backed executable segment occupies [128, 512).
    elf = bytearray(1024)
    struct.pack_into("<16sHHIQQQIHHHHHH", elf, 0, b"\x7fELF\x02\x01\x01", 2, 62, 1,
                     0x400080, 64, 512, 0, 64, 56, 1, 64, 4, 0)
    struct.pack_into("<IIQQQQQQ", elf, 64, 1, 5, 128, 0x400080, 0, 384, 384, 1)
    # The adjacent functions have virtual addresses distinct from file offsets.
    names = b"\x00" + symbol.encode() + b"\x00gaussian::neighbor\x00"
    elf[864:864 + len(names)] = names
    section = struct.Struct("<II4QII2Q")
    section.pack_into(elf, 576, 0, 1, 6, 0x400080, 128, 384, 0, 0, 1, 0)
    section.pack_into(elf, 640, 0, 2, 0, 0, 768, 72, 3, 1, 8, 24)
    section.pack_into(elf, 704, 0, 3, 0, 0, 864, len(names), 0, 0, 1, 0)
    struct.pack_into("<IBBHQQ", elf, 792, 1, 18, 0, 1, 0x400080, 16)
    struct.pack_into("<IBBHQQ", elf, 816, names.index(b"gaussian::neighbor"), 18, 0, 1, 0x400090, 16)
    binary = put(tmp_path / "dock", bytes(elf))
    samples = [dict(seq=i, tid=12 + i % 2, time_ns=100 + i, ip=ip, inline=inline)
               for i, (ip, inline) in enumerate([(128, False), (129, True), (130, None),
                                                 (None, None), (143, False), (144, False)])]
    profile = dict(schema="cpu-samples-v1", backend="native", event="cpu-clock",
                   frequency_hz=997, scope="process-all-threads", pid=12, lost=0,
                   binary=binary["sha256"], samples=samples)
    evidence = dict(schema="cpu-coverage-v1", binary=binary,
                    collector=put(tmp_path / "sampler", b"test collector"),
                    workload=put(tmp_path / "job.json", {"mode": "synthetic"}),
                    verification=None)
    return profile, evidence


def build_log(root, data, leaf, fault=None):
    """Small synthetic Bazel SpawnExec stream, without native verification."""
    def file(ref):
        name = ref["path"]
        package = "dock" if name == "dock.verdict" else "gaussian"
        path = "gaussian/src/lib.rt" if name == "lib.rt" else f"bazel-out/k8/bin/{package}/{name}"
        return dict(path=path, digest={"hash": ref["sha256"], "hashFunctionName": "SHA-256"})

    def step(name, inputs, output):
        crate = "dock" if name == "verdict" else "gaussian"
        cmd = ["rattle", name, "--crate-name", crate, "--output", file(output)["path"]]
        used = list(map(file, inputs))
        if name in {"contracts", "theorem"}:
            folder = "specs" if name == "contracts" else "proofs"
            path = "gaussian/" + folder + "/Lib.antt"
            used.append(dict(path=path, digest={"hash": "b" * 64, "hashFunctionName": "SHA-256"}))
            if name == "theorem":
                cmd.extend(["--contracts", used[1]["path"]])
            cmd.extend(["--antt", "Lib.antt=" + path, "--untracked", used[0]["path"]])
        else:
            if name == "verdict":
                cmd.extend(["-O3", "--whole-program", "--no-fallback"])
            cmd.append(used[0]["path"])
        return dict(mnemonic="Rattle" + name.title(), commandArgs=cmd,
                    targetLabel="@@//gaussian:gaussian", inputs=used,
                    actualOutputs=[file(output)], status="", exitCode=0, cacheHit=False)

    source, contracts, theorem = (leaf[k] for k in ("source", "contracts", "theorem"))
    typing = put(root / "gaussian.typing", b"synthetic typing")
    actions = [step("contracts", [source], contracts), step("theorem", [source, contracts], theorem),
               step("typing", [theorem], typing), step("verdict", [typing], data["verdict"])]
    actions[-1]["targetLabel"] = "//dock:dock"
    if fault == "unused-typing":
        actions[-1]["commandArgs"].pop()
    if fault == "unused-theorem":
        actions[2]["commandArgs"].pop()
    if fault == "wrong-role":
        actions[-1]["commandArgs"].insert(-1, "--bodies")
    if fault == "sliced":
        actions[1]["commandArgs"].append("--sliced")
        actions[-1]["inputs"] = [file(theorem)]
        actions[-1]["commandArgs"][-1] = file(theorem)["path"]
        del actions[2]
    if fault == "missing":
        del actions[0]
    if fault == "source":
        actions[1]["inputs"].pop(0)
    if fault == "unlinked":
        actions[-1]["inputs"].clear()
    if fault == "failed":
        actions[-1]["exitCode"] = 1
    if fault == "fallback":
        actions[-1]["commandArgs"].remove("--no-fallback")
    if fault == "axiom":
        actions[1]["commandArgs"].append("--axiom")
    if fault == "cached":
        actions[1]["cacheHit"] = True
    if fault in ("status", "cacheHit", "exitCode", "targetLabel", "actualOutputs"):
        del actions[-1][fault]
    if fault == "decoy-source":
        actions[1]["inputs"][0]["path"] = "other/src/lib.rt"
    if fault == "decoy-object":
        actions[-1]["inputs"][0]["path"] = "other/gaussian.typing"
    if fault == "algorithm":
        actions[0]["inputs"][0]["digest"]["hashFunctionName"] = "other"
    if fault == "separate":
        actions[-1]["commandArgs"].remove("--whole-program")
    body = put(root / "gaussian.rtb", b"synthetic program body")
    if fault != "missing-body-action":
        generated = step("bodies", [source], body)
        if fault == "stale-body-source":
            generated["inputs"][0]["digest"]["hash"] = "f" * 64
        if fault == "unexpected-export-option":
            actions[0]["commandArgs"].extend(["--export-output", "unexpected.rtg"])
        actions.insert(-1, generated)
    if fault != "missing-body-argument":
        supplied = file(body)
        if fault == "stale-body-hash":
            supplied["digest"]["hash"] = "c" * 64
        actions[-1]["inputs"].append(supplied)
        actions[-1]["commandArgs"].extend(["--bodies", supplied["path"]])
    if fault == "no-verdict":
        actions = [{"mnemonic": "Action", "targetLabel": "@@rattle+//bazel:compiler_logic",
                    "status": "", "cacheHit": False, "exitCode": 0}]
    for action in actions:
        if "inputs" in action:
            action["inputs"].append(dict(path="rattle", isTool=True,
                digest={"hash": "a" * 64, "hashFunctionName": "SHA-256"}))
    stream = "\n".join(json.dumps(a, indent=2) for a in actions)
    return put(root / "build.log", stream.encode())


def verification(tmp_path, evidence, symbol="gaussian::gaussian_pair"):
    source = put(tmp_path / "lib.rt", b"synthetic implementation source")
    leaf = dict(symbol=symbol, start=128, end=144, inline=False, source=source,
                contracts=put(tmp_path / "gaussian.contracts", b"synthetic contracts"),
                theorem=put(tmp_path / "gaussian.theorem", b"synthetic implementation theorem"))
    mapping = dict(schema="rattle-leaves-v1", binary=evidence["binary"]["sha256"], leaves=[leaf])
    evidence["verification"] = dict(
        kind="rattle-whole-program-v1", target="//dock:dock", fallback=False, exit_code=0, axioms=[],
        rattle_revision="3237c1496bb7566637d2bacf51c67d8c984d4e56",
        verdict=put(tmp_path / "dock.verdict", (tmp_path / "dock").read_bytes()),
        ranges=put(tmp_path / "leaves.json", mapping))
    proof = evidence["verification"]
    proof["build_log"] = build_log(tmp_path, proof, leaf)
    return mapping


def measure(root, profile, evidence, *, review=False):
    records, manifest = root / "records.json", root / "evidence.json"
    raw = put(records, profile)
    evidence.update(raw=raw, samples=raw["sha256"])
    digest = put(manifest, evidence)["sha256"]
    return coverage.measure(records, manifest, reviewed_evidence=digest if review else None)


@pytest.mark.parametrize("backend", ["native", "perf"])
def test_all_cpu_time_including_unresolved_frames_stays_in_denominator(tmp_path, backend):
    profile, evidence = fixture(tmp_path)
    profile["backend"] = backend
    baseline = measure(tmp_path, profile, evidence)
    assert baseline["total_samples"] == 6
    assert baseline["verified_samples"] == baseline["coverage"] == 0
    assert baseline["threads"] == {"12": 3, "13": 3}
    assert baseline["by_symbol"] == {}


@pytest.mark.parametrize("link", ["typed", "sliced"])
def test_count_only_exact_reviewed_noninline_leaves_once(tmp_path, link):
    profile, evidence = fixture(tmp_path)
    mapping = verification(tmp_path, evidence)
    proof = evidence["verification"]
    proof["build_log"] = build_log(tmp_path, proof, mapping["leaves"][0], fault=link)
    with pytest.raises(ValueError, match="review"):
        measure(tmp_path, profile, evidence)
    result = measure(tmp_path, profile, evidence, review=True)
    assert result["total_samples"] == 6 and result["verified_samples"] == 2
    assert result["coverage"] == 2 / 6
    assert result["by_symbol"] == {"gaussian::gaussian_pair": 2}
    assert result["counts"] == dict(verified=2, unknown=1, ambiguous=2, unverified=1)
    profile["samples"] = [dict(profile["samples"][0], ip=144)]
    unused = measure(tmp_path, profile, evidence, review=True)
    assert unused["verified_samples"] == 0 and unused["by_symbol"] == {}


@pytest.mark.parametrize("symbol", ["gaussian::other", "gaussian::gaussian_pair.shortcut",
                                    "gaussian::gaussian_pair.thunk", "gaussian::inner::gaussian_pair"])
def test_unaudited_functions_do_not_inherit_crate_credit(tmp_path, symbol):
    profile, evidence = fixture(tmp_path, symbol)
    verification(tmp_path, evidence, symbol)
    with pytest.raises(ValueError, match="implementation"):
        measure(tmp_path, profile, evidence, review=True)


def test_new_source_needs_a_new_build_and_manifest_review(tmp_path):
    profile, evidence = fixture(tmp_path)
    mapping = verification(tmp_path, evidence)
    old = measure(tmp_path, profile, evidence, review=True)["evidence"]
    proof = evidence["verification"]
    leaf = mapping["leaves"][0]
    leaf["source"] = put(tmp_path / "lib.rt", b"revised synthetic implementation")
    proof["ranges"] = put(tmp_path / "leaves.json", mapping)
    with pytest.raises(ValueError, match="implementation proof"):
        measure(tmp_path, profile, evidence, review=True)
    proof["build_log"] = build_log(tmp_path, proof, leaf)
    manifest = tmp_path / "evidence.json"
    put(manifest, evidence)
    with pytest.raises(ValueError, match="review"):
        coverage.measure(tmp_path / "records.json", manifest, reviewed_evidence=old)
    assert measure(tmp_path, profile, evidence, review=True)["verified_samples"] == 2


def test_baseline_cli_keeps_unresolved_samples_without_symbols(tmp_path):
    profile, evidence = fixture(tmp_path)
    data = bytearray((tmp_path / "dock").read_bytes())
    struct.pack_into("<H", data, 60, 0)
    evidence["binary"] = put(tmp_path / "dock", bytes(data))
    profile["binary"] = evidence["binary"]["sha256"]
    measure(tmp_path, profile, evidence)
    output = tmp_path / "report.json"
    subprocess.run([sys.executable, "-m", "bench.coverage_samples", tmp_path / "records.json",
                    tmp_path / "evidence.json", output], check=True)
    report = json.loads(output.read_text())
    assert report["total_samples"] == sum(report["counts"].values()) == 6
    assert report["verified_samples"] == 0


@pytest.mark.parametrize("fault", ["stripped", "alias", "bad-name", "out-of-bounds"])
def test_elf_function_identity_must_be_unambiguous(tmp_path, fault):
    profile, evidence = fixture(tmp_path)
    data = bytearray((tmp_path / "dock").read_bytes())
    if fault == "stripped":
        struct.pack_into("<H", data, 60, 0)
    if fault == "alias":
        struct.pack_into("<Q", data, 824, 0x400088)
    if fault == "bad-name":
        struct.pack_into("<I", data, 792, 300)
    if fault == "out-of-bounds":
        struct.pack_into("<Q", data, 664, 8192)
    evidence["binary"] = put(tmp_path / "dock", bytes(data))
    profile["binary"] = evidence["binary"]["sha256"]
    verification(tmp_path, evidence)
    with pytest.raises(ValueError):
        measure(tmp_path, profile, evidence, review=True)


@pytest.mark.parametrize("field,value", [
    ("samples", []), ("pid", True), ("frequency_hz", 0), ("frequency_hz", 999.0),
    ("event", "wall-clock"), ("scope", "one-thread"), ("lost", 1), ("lost", False),
    ("backend", "simulated"), ("binary", "0" * 64), ("verified", True),
])
def test_profile_cannot_omit_cpu_time_or_claim_coverage(tmp_path, field, value):
    profile, evidence = fixture(tmp_path)
    profile[field] = value
    with pytest.raises(ValueError):
        measure(tmp_path, profile, evidence)


@pytest.mark.parametrize("change", [
    {"tid": False}, {"seq": 3}, {"seq": 2.0}, {"ip": 127}, {"ip": 512}, {"ip": 128.0},
    {"inline": 0}, {"time_ns": 100}, {"time_ns": -1}, {"weight": 10}, {"callers": [128]},
])
def test_reject_duplicate_samples_bad_addresses_and_nested_counts(tmp_path, change):
    profile, evidence = fixture(tmp_path)
    profile["samples"][2].update(change)
    with pytest.raises(ValueError):
        measure(tmp_path, profile, evidence)


@pytest.mark.parametrize("key", ["binary", "workload", "collector", "raw", "samples"])
def test_capture_is_bound_to_the_evidence_files(tmp_path, key):
    profile, evidence = fixture(tmp_path)
    measure(tmp_path, profile, evidence)
    if key == "samples":
        evidence[key] = "f" * 64
        put(tmp_path / "evidence.json", evidence)
    else:
        (tmp_path / evidence[key]["path"]).write_bytes(b"changed")
    with pytest.raises(ValueError):
        coverage.measure(tmp_path / "records.json", tmp_path / "evidence.json")


@pytest.mark.parametrize("change", [
    {"kind": "rustc-development"}, {"kind": "standalone-antt"}, {"fallback": True},
    {"exit_code": 1}, {"exit_code": False}, {"axioms": ["assumed"]}, {"target": "//probe:probe"},
    {"rattle_revision": "0" * 40}, {"verdict": None}, {"build_log": None}, {"ranges": None},
])
def test_review_does_not_override_missing_or_ineligible_verification(tmp_path, change):
    profile, evidence = fixture(tmp_path)
    verification(tmp_path, evidence)
    evidence["verification"].update(change)
    with pytest.raises(ValueError):
        measure(tmp_path, profile, evidence, review=True)


@pytest.mark.parametrize("fault", [
    "missing", "source", "unlinked", "failed", "fallback", "axiom", "cached",
    "missing-body-action", "stale-body-source", "missing-body-argument", "stale-body-hash",
    "unexpected-export-option",
    "status", "cacheHit", "exitCode", "targetLabel", "actualOutputs", "no-verdict",
    "decoy-source", "decoy-object", "algorithm", "separate", "unused-typing", "unused-theorem", "wrong-role",
])
def test_contract_proof_must_reach_the_sampled_verdict_in_the_actual_build(tmp_path, fault):
    profile, evidence = fixture(tmp_path)
    mapping = verification(tmp_path, evidence)
    proof = evidence["verification"]
    proof["build_log"] = build_log(tmp_path, proof, mapping["leaves"][0], fault=fault)
    with pytest.raises(ValueError):
        measure(tmp_path, profile, evidence, review=True)


@pytest.mark.parametrize("fault", [
    "source", "theorem", "contracts", "wrong-verdict", "wrong-binary", "overlap",
    "rust-source", "standalone", "inline", "range", "empty", "wildcard", "neighbor", "rename",
])
def test_unreviewable_code_cannot_own_a_leaf(tmp_path, fault):
    profile, evidence = fixture(tmp_path)
    mapping = verification(tmp_path, evidence)
    proof = evidence["verification"]
    leaf = mapping["leaves"][0]
    if fault in ("source", "theorem", "contracts"):
        (tmp_path / leaf[fault]["path"]).write_bytes(b"changed")
    if fault == "wrong-verdict":
        proof["verdict"] = put(tmp_path / "dock.verdict", b"not the sampled image")
    if fault == "wrong-binary":
        mapping["binary"] = "0" * 64
    if fault == "overlap":
        mapping["leaves"].append(dict(deepcopy(leaf), start=143, end=150))
    if fault == "rust-source":
        leaf["source"] = put(tmp_path / "oracle.rs", b"Rust substitute")
    if fault == "standalone":
        leaf["theorem"] = put(tmp_path / "Lib.antt", b"standalone lemma")
    if fault == "inline":
        leaf["inline"] = True
    if fault == "range":
        leaf["start"] = 127
    if fault == "empty":
        leaf["end"] = leaf["start"]
    if fault == "wildcard":
        leaf["symbol"] = "gaussian::*"
    if fault == "neighbor":
        leaf["end"] += 1
    if fault == "rename":
        leaf["symbol"] = "gaussian::neighbor"
    proof["ranges"] = put(tmp_path / "leaves.json", mapping)
    with pytest.raises(ValueError):
        measure(tmp_path, profile, evidence, review=True)
