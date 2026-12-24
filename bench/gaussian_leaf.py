"""Replay a native capture and mark only independently reviewed instruction PCs.

Run as python -m bench.gaussian_leaf. This supplies inline metadata to
coverage_samples, which separately checks the Rattle verification evidence.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from bench.sample_cpu import replay


SYMBOL = "gaussian::gaussian_pair"
# Exact reviewed gaussian/src/lib.rt, including #[inline(never)] and both exp calls.
SOURCE = "47cfba34f9709917a71804914e6348c01c61bd5a72aa54a30cfcb3bb371fca7f"
OPERATIONS = {
    "far": {"subsd"},
    "first_exponent": {"mulsd"},
    "second_exponent": {"mulsd"},
    "first_component": {"mulsd"},
    "second_component": {"mulsd"},
    "energy": {"addsd"},
    "derivative": {"mulsd", "subsd"},
}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _fields(obj, keys):
    if not isinstance(obj, dict) or set(obj) != set(keys.split()):
        raise ValueError(f"expected fields {keys}")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def _pinned(path, digest):
    data = Path(path).read_bytes()
    if _sha(data) != digest:
        raise ValueError(f"digest mismatch for {path}")
    return json.loads(data, object_pairs_hook=_unique)


def _tool(*args):
    process = subprocess.run(args, check=True, env={**os.environ, "LC_ALL": "C"},
                             capture_output=True)
    if process.stderr:
        raise ValueError(f"unexpected {args[0]} diagnostic")
    return process.stdout.decode().splitlines()


def _symbol(binary, symbol=SYMBOL):
    """Require an unaliased, nonempty global function and unique PT_LOAD translation."""
    functions = []
    symtab = False
    for line in _tool("readelf", "-Ws", binary):
        if line.startswith("Symbol table "):
            symtab = line.startswith("Symbol table '.symtab'")
        fields = line.split(maxsplit=7)
        if len(fields) < 7 or fields[3] not in ("FUNC", "IFUNC") or not fields[6].isdigit():
            continue
        start = int(fields[1], 16)
        functions.append((start, start + int(fields[2], 0), fields[-1],
                          symtab and fields[3:5] == ["FUNC", "GLOBAL"]))
    found = [f for f in functions if f[2] == symbol]
    if len(found) != 1 or not found[0][3]:
        raise ValueError("missing or ambiguous ELF symbol")
    lo, hi = found[0][:2]
    if lo >= hi or any(a < hi and lo < max(a + 1, b) and name != symbol
                       for a, b, name, _ in functions):
        raise ValueError("empty or aliased Gaussian function")
    offsets = []
    for line in _tool("readelf", "-Wl", binary):
        fields = line.split()
        if fields[:1] != ["LOAD"] or "E" not in "".join(fields[6:-1]):
            continue
        offset, base, size = (int(fields[i], 16) for i in (1, 2, 4))
        if base <= lo < hi <= base + size:
            offsets.append(offset + lo - base)
    if len(offsets) != 1:
        raise ValueError("missing or ambiguous executable ELF mapping")
    return lo, hi, offsets[0]


def instructions(binary, digest, *, symbol=SYMBOL, end_offset=None, operands=False):
    """Disassemble from the symbol entry and validate every instruction byte."""
    binary = Path(binary).resolve(strict=True)
    image = binary.read_bytes()
    if _sha(image) != digest or image[:7] != b"\x7fELF\x02\x01\x01" or image[18:20] != b">\0":
        raise ValueError("expected exact x86-64 ELF")
    lo, hi, offset = _symbol(binary, symbol)
    if end_offset is not None:
        if not offset < end_offset <= offset + hi - lo:
            raise ValueError("stop outside ELF function")
        hi = lo + end_offset - offset
    lines = _tool("objdump", "-dwz", "-M", "intel", "-j", ".text",
                  f"--start-address={lo}", f"--stop-address={hi}", binary)
    code = {}
    cursor = lo
    for line in lines:
        fields = line.split("\t")
        if len(fields) < 3 or not fields[0].endswith(":"):
            continue
        address = int(fields[0][:-1], 16)
        data = bytes.fromhex(fields[1])
        mnemonic = fields[2].split()[0]
        pos = offset + address - lo
        if (address != cursor or not 1 <= len(data) <= 15 or mnemonic in (".byte", "(bad)")
                or image[pos:pos + len(data)] != data):
            raise ValueError("ambiguous instruction boundaries or mismatched bytes")
        code[pos] = data.hex(), " ".join(fields[2].split()) if operands else mnemonic
        cursor += len(data)
    if cursor != hi or _sha(binary.read_bytes()) != digest:
        raise ValueError("incomplete disassembly or changed ELF")
    return code


def direct_starts(entries, code):
    if not isinstance(entries, list) or not entries:
        raise ValueError("missing reviewed instructions")
    starts = set()
    for item in entries:
        _fields(item, "start end bytes operation inline_stack reason")
        start, end = item["start"], item["end"]
        if (type(start) is not int or type(end) is not int or start in starts
                or start not in code or item["inline_stack"] != [SYMBOL]
                or not isinstance(item["reason"], str) or not item["reason"].strip()):
            raise ValueError("unreviewed, duplicate or nested instruction")
        data, mnemonic = code[start]
        if (item["bytes"] != data or end != start + len(data) // 2
                or not isinstance(item["operation"], str)
                or mnemonic.removeprefix("v") not in OPERATIONS.get(item["operation"], ())):
            raise ValueError("instruction is not an exact direct scalar operation")
        starts.add(start)
    return starts


def _approved(binary, digest, ranges, review, pin):
    audit = _pinned(review, pin)
    _fields(audit, "schema binary ranges_sha256 instructions")
    if audit["schema"] != "gaussian-instruction-review-v1" or audit["binary"] != digest:
        raise ValueError("wrong Gaussian instruction review")
    mapping = _pinned(ranges, audit["ranges_sha256"])
    _fields(mapping, "schema binary leaves")
    if (mapping["schema"] != "rattle-leaves-v1" or mapping["binary"] != digest
            or not isinstance(mapping["leaves"], list)):
        raise ValueError("incompatible Rattle leaf map")
    code = instructions(binary, digest)
    starts = direct_starts(audit["instructions"], code)
    pending = starts.copy()
    for leaf in mapping["leaves"]:
        _fields(leaf, "symbol start end inline source contracts theorem")
        _fields(leaf["source"], "path sha256")
        start, end = leaf["start"], leaf["end"]
        if (type(start) is not int or type(end) is not int or start not in pending
                or end != start + len(code[start][0]) // 2 or leaf["symbol"] != SYMBOL
                or leaf["source"]["sha256"] != SOURCE or leaf["inline"] is not False):
            raise ValueError("leaf map disagrees with reviewed instructions")
        pending.remove(start)
    if pending:
        raise ValueError("missing audited leaf")
    return starts


def derive(raw, binary, identity, identity_sha256, records, *,
           ranges=None, review=None, review_sha256=None):
    """Keep every original event. An eligible IP must be an instruction start."""
    profile = replay(raw, binary, identity, identity_sha256)
    original = json.dumps(profile, separators=(",", ":")).encode()
    if original != Path(records).read_bytes() or profile["lost"] or not profile["samples"]:
        raise ValueError("incomplete capture or records differ from raw replay")
    if ranges is None and review is None and review_sha256 is None:
        return profile
    if not (ranges and review and review_sha256):
        raise ValueError("positive attribution requires a complete independently pinned review")
    starts = _approved(binary, profile["binary"], ranges, review, review_sha256)
    for row in profile["samples"]:
        if row["ip"] in starts:
            row["inline"] = False
    return profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "binary", "identity", "records", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--identity-sha256", required=True)
    parser.add_argument("--ranges", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--review-sha256")
    args = parser.parse_args()
    profile = derive(args.raw, args.binary, args.identity, args.identity_sha256, args.records,
                     ranges=args.ranges, review=args.review, review_sha256=args.review_sha256)
    with args.output.open("x") as out:
        json.dump(profile, out, separators=(",", ":"))


if __name__ == "__main__":
    main()
