"""Estimate the share of target CPU time in verified Rattle leaf instructions.

Run python -m bench.coverage_samples records.json evidence.json report.json.
The capture is a fixed-frequency Linux CPU clock stream. Include every sample
from the target and all its threads, including external library time.
The collector excludes kernel and hypervisor execution.
Each event has a zero-based seq, tid, monotonic time_ns, ip (file offset in
the target ELF or null) and inline (false only for unambiguous leaves).
Absolute PCs must be relocated by the collector using the active mapping.
Never expand callers into events. Native collectors may emit this format
directly and use the same file as the raw capture.

The manifest names files by relative path and SHA-256. verification=null is
the unverified baseline. Positive credit requires --reviewed-evidence with
the independently reviewed SHA-256 of the entire manifest. Review must
establish capture completeness, representative workload, actual toolchain
identity and the implementation contract behind each exact [start,end)
range. Digests alone cannot establish any of these. Archive an uncached
Bazel --execution_log_json_file build, the contracts, theorem, sources and
unstripped dock.verdict. Only gaussian::gaussian_pair is eligible, inside
its single matching ELF function. A source change needs a fresh build and
review. The tests demonstrate both schemas with synthetic data only.
"""
import argparse
from bisect import bisect_right
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def _invalid(value):
    raise ValueError(f"nonfinite JSON value {value}")


_JSON = json.JSONDecoder(object_pairs_hook=_unique, parse_constant=_invalid)


def _fields(obj, fields):
    if not isinstance(obj, dict) or obj.keys() != set(fields.split()):
        raise ValueError(f"expected exactly these fields: {fields}")


def _uint(value, minimum=0):
    return type(value) is int and minimum <= value < 2**64


def _artifact(root, ref, *, load=False):
    _fields(ref, "path sha256")
    name = ref["path"]
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("expected relative evidence path")
    path = root / name
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"missing or empty evidence {path}")
    with path.open("rb") as stream:
        data = stream.read() if load else None
        digest = hashlib.sha256(data) if load else hashlib.file_digest(stream, "sha256")
    if digest.hexdigest() != ref["sha256"]:
        raise ValueError(f"evidence digest mismatch for {path}")
    return data


def _executable_segments(image):
    """Read only the file-backed executable PT_LOAD ranges of a little-endian ELF64."""
    if len(image) < 64 or not image.startswith(b"\x7fELF\x02\x01\x01"):
        raise ValueError("expected ELF64")
    kind, machine, version, _, phoff = struct.unpack_from("<HHIQQ", image, 16)
    header, size, count = struct.unpack_from("<HHH", image, 52)
    if (kind not in (2, 3) or machine != 62 or version != 1 or header != 64
            or size != 56 or phoff < header or phoff + count * size > len(image)):
        raise ValueError("invalid x86-64 program headers")
    ranges = []
    for i in range(count):
        segment, flags, start, _, _, length, memory, _ = struct.unpack_from(
            "<II6Q", image, phoff + i * size)
        if segment == 1 and flags & 1 and length:
            if length > memory or start + length > len(image):
                raise ValueError("invalid executable segment")
            ranges.append((start, start + length))
    if not ranges:
        raise ValueError("no executable segment")
    return ranges


def _functions(image):
    """Translate the Rattle linker's ELF64 STT_FUNC entries to file offsets."""
    offset, = struct.unpack_from("<Q", image, 40)
    size, count = struct.unpack_from("<HH", image, 58)
    if size != 64 or not count or offset + count * size > len(image):
        raise ValueError("missing ELF section headers")
    sections = [struct.unpack_from("<II4QII2Q", image, offset + i * size) for i in range(count)]
    tables = [section for section in sections if section[1] == 2]  # SHT_SYMTAB
    if len(tables) != 1:
        raise ValueError("expected one Rattle ELF symbol table")
    _, _, _, _, start, length, link, _, _, stride = tables[0]
    if (stride != 24 or length % stride or start + length > len(image)
            or link >= count or sections[link][1] != 3):  # SHT_STRTAB
        raise ValueError("malformed ELF symbol table")
    strings, nbytes = sections[link][4:6]
    if strings + nbytes > len(image):
        raise ValueError("malformed ELF string table")
    for entry in range(start, start + length, stride):
        name, info, _, index, address, n = struct.unpack_from("<IBBHQQ", image, entry)
        if info & 15 != 2 or not index or not n:
            continue
        end = image.find(b"\0", strings + name, strings + nbytes)
        if end < 0 or index >= count:
            raise ValueError("invalid function name or section")
        flags, base, file_offset, span = sections[index][2:6]
        if not flags & 4 or not base <= address < address + n <= base + span:
            raise ValueError("function outside executable section")
        first = file_offset + address - base
        yield first, first + n, image[strings + name:end]


def _files(entries):
    """Keep execution-root paths so equal basenames cannot bridge different actions."""
    if not isinstance(entries, list):
        raise ValueError("missing Bazel file list")
    result = set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("invalid Bazel file entry")
        if "digest" not in entry:  # Empty files and unresolved symlinks cannot establish a link.
            continue
        digest = entry["digest"]
        if (not isinstance(digest, dict) or digest.get("hashFunctionName") != "SHA-256"
                or not isinstance(digest.get("hash"), str) or not re.fullmatch("[0-9a-f]{64}", digest["hash"])):
            raise ValueError("invalid Bazel SHA-256 file digest")
        result.add((entry["path"], digest["hash"]))
    return result


# Exact selections in Rattle 3237c1496, library/{core,alloc,std}/BUILD.bazel.
# docs/REFERENCE.md requires the program verdict to reject reachable omissions.
CORE = "rattle+//library/core:core"
_LIBRARY_SELECTIONS = {
    CORE: (
        "any-outline-unproved", "mem-unproved", "object-unproved", "slice-disjoint-unproved"),
    "rattle+//library/alloc:alloc": ("alloc-unproved", "object-unproved", "vec-unproved"),
    "rattle+//library/std:std": (
        "error-unproved", "object-unproved", "rc-object-counts-unproved",
        "string-unproved", "sync-arc-object-counts-unproved"),
}


def _action_key(target, kind, args):
    tests = target.endswith(".tests")
    if tests != ("--tests" in args):
        raise ValueError("test and production actions cannot be interchanged")
    modules = []
    for i, arg in enumerate(args):
        if arg == "--unproved-module" and i + 1 < len(args):
            modules.append(args[i+1])
        elif arg.partition("=")[0] in {"--axiom", "--unproved", "--unproved-module", "--image", "--mir"}:
            raise ValueError(f"ineligible verification flag {arg}")
    if modules and (kind != "RattleTheorem" or
                    tuple(modules) != _LIBRARY_SELECTIONS.get(target.removesuffix(".tests"))):
        raise ValueError(f"unreviewed module selection in {target}")
    if tests and kind == "RattleTheorem":
        # The pinned rules emit separate standalone and linked test theorems.
        name = target.rsplit(":", 1)[-1]
        outputs = [Path(a).name for a in args if Path(a).name in
                   (name + ".theorem", name + ".linked-theorem")]
        if len(outputs) != 1:
            raise ValueError("ambiguous test theorem")
        return target, outputs[0]
    return target, kind


# Pinned compiler/cli/src/arguments.rt and bazel/proofs.bzl. A path used as
# an option value (e.g. --bodies) is not a positional implementation proof.
_SWITCHES = {"--untracked", "--tests", "--sliced", "-O3", "--whole-program", "--no-fallback"}
_VALUES = {
    "--crate-name", "--library-crates", "--output", "--export-output", "--threads", "--logic-hashes", "--logic",
    "--checked-logic", "--max-type-depth", "--interface", "--codegen-interface", "--contracts",
    "--antt", "--spec", "--unproved-module", "--bodies",
}


def _arguments(args):
    options, positional = {}, []
    words = iter(args[2:])
    for word in words:
        if word in _VALUES:
            value = next(words, None)
            if not value or value.startswith("-"):
                raise ValueError(f"missing value for {word}")
            options.setdefault(word, []).append(value)
        elif word in _SWITCHES:
            if word in options:
                raise ValueError(f"duplicate switch {word}")
            options[word] = []
        elif word.startswith("-"):
            raise ValueError(f"unreviewed compiler option {word}")
        else:
            positional.append(word)
    return options, positional


_PROJECT_LIBRARIES = {"//gaussian:gaussian", "//physics:physics", "//kernel:contact"}

# Old contact implementations consumed only Lib.antt. Identify the layout
# from the theorem's source digest so dropping both new edges cannot downgrade it.
_PRE_LOOP_CONTACT = {
    "c76cb11b257c299d245e9e4bc78aebff705e46576bef8d78ce99abf03351a0b3",  # c98aa8e9
    "54306085c8e2f56cd0952f87b108f4f52d732c1a2b41e31aeeeb9f1dc943727e",  # 9d3f6095
    "a8699284d72e5091da393971968e81f2849a2fbd5e9909dcc714ab8e1c5ba488",  # 17fefefb
    "6538ee430894172db9d264d9bd4f09a922aeb2fef87de0df16148723731b62f6",  # 969cee25
    "982b9bb7fcd2f82948e0ef747b78faa156659cf524ae53ac5ce5bbe949a712aa",  # bfc922d5
}


def _bound_files(target, kind, args, inputs, outputs, *, libraries=_PROJECT_LIBRARIES):
    options, positional = _arguments(args)
    if "--export-output" in options and (kind != "RattleBodies" or len(options["--export-output"]) != 1):
        raise ValueError(f"misplaced body export for {target}")
    crate = target.rsplit(":", 1)[-1].split(".")[0]
    output = options.get("--output", [])
    if options.get("--crate-name") != [crate] or len(output) != 1:
        raise ValueError(f"ambiguous crate or output for {target}")
    actual = {(path, sha) for path, sha in outputs if path == output[0]}
    if len(actual) != 1:
        raise ValueError(f"missing declared output for {target}")
    paths = {path for path, _ in inputs}
    if kind in ("RattleTyping", "RattleVerdict"):
        proofs = {p for p in paths if p.endswith((".typing", ".theorem", ".linked-theorem"))}
        if set(positional) != proofs or len(positional) != len(proofs):
            raise ValueError(f"unused or ambiguous positional proof inputs for {target}")
        if kind == "RattleTyping" and (len(proofs) != 1 or not positional[0].endswith(".theorem")):
            raise ValueError(f"missing implementation theorem for {target}")
        if kind == "RattleVerdict" and not {"--no-fallback", "--whole-program", "-O3"} <= options.keys():
            raise ValueError(f"unexpected verdict options for {target}")
        if kind == "RattleVerdict":
            bodies = options.get("--bodies", [])
            if set(bodies) != {p for p in paths if p.endswith(".rtb")} or len(set(bodies)) != len(bodies):
                raise ValueError(f"unused or ambiguous compiled bodies for {target}")
    elif target in libraries:
        package = target.removeprefix("//").partition(":")[0]
        if positional != [f"{package}/src/lib.rt"] or positional[0] not in paths:
            raise ValueError(f"wrong source argument for {target}")
        if kind != "RattleBodies":
            folder = "specs" if kind == "RattleContracts" else "proofs"
            modules = ["Lib.antt"]
            if crate == "physics" and kind == "RattleTheorem":
                modules.append("Operators.antt")
            if target == "//kernel:contact" and kind == "RattleTheorem":
                if dict(inputs)[positional[0]] not in _PRE_LOOP_CONTACT:
                    modules.insert(0, "Invariants.antt")
                if {p for p in paths if p.startswith("kernel/proofs/")} != {
                        "kernel/proofs/" + name for name in modules}:
                    raise ValueError("wrong contact proof inputs")
            sources = {name: f"{package}/{folder}/{name}" for name in modules}
            bindings = [name + "=" + path for name, path in sources.items()]
            if not set(sources.values()) <= paths or sorted(options.get("--antt", [])) != bindings:
                raise ValueError(f"wrong specification or proof argument for {target}")
    if target in libraries and kind != "RattleBodies":
        contracts = options.get("--contracts", [])
        if len(set(contracts)) != len(contracts) or not set(contracts) <= paths:
            raise ValueError(f"invalid contract arguments for {target}")
        required = [crate] if kind == "RattleTheorem" else []
        if crate == "physics":
            required.extend(("gaussian", "contact"))
        for name in required:
            if sum(Path(p).name == name + ".contracts" for p in contracts) != 1:
                raise ValueError(f"missing or ambiguous {name} contract for {target}")
        inputs = {(p, sha) for p, sha in inputs if not p.endswith(".contracts") or p in contracts}
    return inputs, actual


def _actions(data, *, compiler=None, core_check=None, extra_libraries=()):
    """Bazel 9 SpawnExec messages are concatenated JSON objects, possibly multiline."""
    text = data.decode()
    i = 0
    actions = {}
    libraries = _PROJECT_LIBRARIES.union(extra_libraries)
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        action, i = _JSON.raw_decode(text, i)
        if not isinstance(action, dict) or not isinstance(action.get("mnemonic"), str):
            raise ValueError("invalid Bazel action record")
        kind = action["mnemonic"]
        if kind == "RattleBodies":
            label = str(action.get("targetLabel", "")).removeprefix("@@")
            if label not in libraries:
                if label != CORE or core_check is None:
                    continue
        elif kind not in ("RattleContracts", "RattleTheorem", "RattleTyping", "RattleVerdict"):
            continue
        # The pinned Bazel JSON writer emits scalar defaults even for successful spawns.
        if (not isinstance(action.get("targetLabel"), str) or not action["targetLabel"]
                or action.get("status") != "" or action.get("cacheHit") is not False
                or not _uint(action.get("exitCode")) or action["exitCode"] != 0):
            raise ValueError(f"missing or unsuccessful build action {kind}")
        target = action["targetLabel"].removeprefix("@@")
        args = action.get("commandArgs")
        if (not isinstance(args, list) or not all(isinstance(word, str) for word in args)
                or len(args) < 2 or args[1] != kind[6:].lower()):
            raise ValueError(f"ambiguous or ineligible build action {kind} for {target}")
        key = _action_key(target, kind, args)
        if key in actions:
            raise ValueError(f"duplicate build action {key}")
        inputs = _files(action.get("inputs"))
        paths = [row["path"] for row in action["inputs"]]
        tools = [row for row in action["inputs"] if row["path"] == args[0] and row.get("isTool") is True]
        if len(tools) != 1 or len(paths) != len(set(paths)):
            raise ValueError(f"unbound compiler or duplicate input for {key}")
        if compiler is None:
            compiler = tools[0].get("digest", {}).get("hash")
        if (args[0], compiler) not in inputs:
            raise ValueError(f"unexpected compiler identity for {key}")
        outputs = _files(action.get("actualOutputs"))
        if target == CORE and core_check is not None:
            core_check(kind, *_arguments(args))
        actions[key] = _bound_files(target, kind, args, inputs, outputs, libraries=libraries)
    contact_sources = {h for (label, _), (inputs, _) in actions.items()
                       if label == "//kernel:contact"
                       for p, h in inputs if p == "kernel/src/lib.rt"}
    if len(contact_sources) > 1:
        raise ValueError("contact actions disagree on implementation source")
    return actions


def _linked(outputs, inputs, filename, sha=None):
    return any(Path(path).name == filename and (sha is None or digest == sha)
               for path, digest in outputs & inputs)


def _check_leaf(root, leaf, actions, linked):
    """Check that the implementation theorem reaches this specific program verdict."""
    symbol = leaf["symbol"]
    if symbol != "gaussian::gaussian_pair" or leaf["inline"] is not False:
        raise ValueError("unattributable implementation")
    target = "//gaussian:gaussian"
    for key in ("source", "contracts", "theorem"):
        _artifact(root, leaf[key])
    source = Path(leaf["source"]["path"])
    if source.suffix != ".rt":
        raise ValueError("expected Rattle source")
    src = ("gaussian/src/lib.rt", leaf["source"]["sha256"])
    theorem = leaf["theorem"]["sha256"]
    contract_inputs, contract_outputs = actions.get((target, "RattleContracts"), (set(), set()))
    proof_inputs, proof_outputs = actions.get((target, "RattleTheorem"), (set(), set()))
    if (src not in contract_inputs or src not in proof_inputs
            or not _linked(contract_outputs, proof_inputs, "gaussian.contracts", leaf["contracts"]["sha256"])):
        raise ValueError(f"missing implementation proof for {symbol}")
    body_inputs, body_outputs = actions.get((target, "RattleBodies"), (set(), set()))
    if src not in body_inputs or not _linked(body_outputs, linked, "gaussian.rtb"):
        raise ValueError(f"unlinked native body for {symbol}")
    if not _linked(proof_outputs, linked, "gaussian.theorem", theorem):
        inputs, outputs = actions.get((target, "RattleTyping"), (set(), set()))
        if (not _linked(proof_outputs, inputs, "gaussian.theorem", theorem)
                or not _linked(outputs, linked, "gaussian.typing")):
            raise ValueError(f"unlinked theorem for {symbol}")


def _leaves(root, proof, binary, image, segments):
    _fields(proof, "kind target fallback exit_code axioms rattle_revision verdict build_log ranges")
    if (proof["kind"] != "rattle-whole-program-v1" or proof["target"] != "//dock:dock"
            or proof["rattle_revision"] != "3237c1496bb7566637d2bacf51c67d8c984d4e56"
            or proof["fallback"] is not False or proof["axioms"] != []
            or not _uint(proof["exit_code"]) or proof["exit_code"] != 0):
        raise ValueError("ineligible Rattle verification")
    _artifact(root, proof["verdict"])
    actions = _actions(_artifact(root, proof["build_log"], load=True))
    linked, outputs = actions.get((proof["target"], "RattleVerdict"), (set(), set()))
    if (proof["verdict"]["sha256"] != binary
            or not any(Path(path).name == "dock.verdict" and sha == binary for path, sha in outputs)):
        raise ValueError("sampled binary does not match the Rattle verdict")
    mapping = _JSON.decode(_artifact(root, proof["ranges"], load=True).decode())
    _fields(mapping, "schema binary leaves")
    if (mapping["schema"] != "rattle-leaves-v1" or mapping["binary"] != binary
            or not isinstance(mapping["leaves"], list) or not mapping["leaves"]):
        raise ValueError("missing or mismatched leaf map")
    functions = list(_functions(image))
    ranges = []
    for leaf in mapping["leaves"]:
        _fields(leaf, "symbol start end inline source contracts theorem")
        start, end = leaf["start"], leaf["end"]
        if (not _uint(start) or not _uint(end)
                or not any(lo <= start < end <= hi for lo, hi in segments)):
            raise ValueError("range outside executable code")
        _check_leaf(root, leaf, actions, linked)
        owners = [(a, b, name) for a, b, name in functions if a < end and start < b]
        if len(owners) != 1:
            raise ValueError("missing or ambiguous ELF function")
        a, b, name = owners[0]
        if not a <= start < end <= b or name != leaf["symbol"].encode():
            raise ValueError("reviewed range disagrees with ELF symbol")
        ranges.append((start, end, leaf["symbol"]))
    ranges.sort()
    if any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
        raise ValueError("overlapping implementation ranges")
    return ranges


def _count(profile, segments, ranges):
    starts = [r[0] for r in ranges]
    counts = dict(verified=0, unknown=0, ambiguous=0, unverified=0)
    symbols, threads, seen = Counter(), Counter(), set()
    for seq, sample in enumerate(profile["samples"]):
        _fields(sample, "seq tid time_ns ip inline")
        tid, time = sample["tid"], sample["time_ns"]
        ip, inline = sample["ip"], sample["inline"]
        if (not _uint(sample["seq"]) or sample["seq"] != seq or not _uint(tid, 1)
                or not _uint(time) or (tid, time) in seen or (inline is not None and type(inline) is not bool)):
            raise ValueError(f"invalid or duplicate CPU sample {seq}")
        seen.add((tid, time))
        threads[str(tid)] += 1
        if ip is None:
            counts["unknown"] += 1
        elif not _uint(ip) or not any(a <= ip < b for a, b in segments):
            raise ValueError(f"invalid ELF offset in sample {seq}")
        elif inline is not False:
            counts["ambiguous"] += 1
        else:
            i = bisect_right(starts, ip) - 1
            if i < 0 or ip >= ranges[i][1]:
                counts["unverified"] += 1
            else:
                counts["verified"] += 1
                symbols[ranges[i][2]] += 1
    total = len(profile["samples"])
    return dict(total_samples=total, verified_samples=counts["verified"],
                coverage=counts["verified"] / total, counts=counts,
                by_symbol=dict(symbols), threads=dict(threads))


def measure(records, evidence, *, reviewed_evidence=None):
    root = evidence.parent
    raw = evidence.read_bytes()
    identity = hashlib.sha256(raw).hexdigest()
    manifest = _JSON.decode(raw.decode())
    _fields(manifest, "schema samples binary collector workload raw verification")
    if manifest["schema"] != "cpu-coverage-v1":
        raise ValueError("unexpected coverage schema")
    if (manifest["verification"] is not None or reviewed_evidence is not None) and reviewed_evidence != identity:
        raise ValueError("expected an independently reviewed evidence digest")
    for name in ("collector", "workload", "raw"):
        _artifact(root, manifest[name])
    image = _artifact(root, manifest["binary"], load=True)
    segments = _executable_segments(image)
    binary = manifest["binary"]["sha256"]
    data = records.read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest["samples"]:
        raise ValueError("changed sample stream")
    profile = _JSON.decode(data.decode())
    _fields(profile, "schema backend event frequency_hz scope pid lost binary samples")
    if (profile["schema"] != "cpu-samples-v1" or profile["backend"] not in ("perf", "native")
            or profile["event"] != "cpu-clock" or profile["scope"] != "process-all-threads"
            or not _uint(profile["pid"], 1) or not _uint(profile["frequency_hz"], 1)
            or not _uint(profile["lost"]) or profile["lost"] != 0 or profile["binary"] != binary
            or not isinstance(profile["samples"], list) or not profile["samples"]):
        raise ValueError("missing or incomplete process-wide CPU profile")
    proof = manifest["verification"]
    ranges = [] if proof is None else _leaves(root, proof, binary, image, segments)
    return dict(schema="cpu-coverage-result-v1", evidence=identity, binary=binary,
                samples=manifest["samples"], verification=proof is not None,
                backend=profile["backend"], pid=profile["pid"], frequency_hz=profile["frequency_hz"],
                **_count(profile, segments, ranges))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("records", "evidence", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--reviewed-evidence", help="externally reviewed manifest SHA-256")
    args = parser.parse_args()
    report = measure(args.records, args.evidence, reviewed_evidence=args.reviewed_evidence)
    with args.output.open("x") as output:
        json.dump(report, output, sort_keys=True, indent=2, allow_nan=False)
        output.write("\n")
