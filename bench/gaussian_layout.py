"""Inspect the two archived GCALL02 images without executing either one."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from bench.gaussian_leaf import _symbol, _tool, instructions


DIGESTS = {
    "A": "3e10245d43e3fad10ad5e63bc967eba49b66a5bab75cb7df5da27a2ae5d42322",
    "B": "9f8369d046332026b1168d8d8196f53e5986c4131327c9a7980c694ded461f05",
}
CART = "physics::objective::impl-Search::cartesian_observed#4e189885ef6ef489"
SCORE = "physics::score::compute"
EXP = "core::num::elementary::exp::impl-f64::exp"
CALLEE = {"A": "gaussian::gaussian_pair", "B": "physics::pair_contacts"}
# First byte past the final instruction, before traps and constant tables.
# Manual review of these exact ELFs. Neither the first ret nor st_size works.
ENDS = {"A": (0x4E79D, 0x719D4, 0x4F230), "B": (0x4E794, 0x719E8, 0x4F44C)}
SCALAR = {"vaddsd", "vsubsd", "vmulsd", "vdivsd", "vsqrtsd"}
WIDTH = {"QWORD": 8, "XMMWORD": 16, "YMMWORD": 32}


def calls(code, bias, name, target):
    """Match rel32 targets and names independently at instruction starts."""
    sites = []
    for offset, (data, text) in code.items():
        raw = bytes.fromhex(data)
        named = text.startswith("call ") and text.endswith(f"<{name}>")
        pc = offset + bias
        if raw[:1] == b"\xe8" and len(raw) == 5:
            address = pc + 5 + int.from_bytes(raw[1:], "little", signed=True)
            if address == target and text == f"call {target:x} <{name}>":
                sites.append(pc)
                continue
            if address == target:
                raise ValueError("wrong call label or address")
        if named:
            raise ValueError("wrong call instruction")
    return sites


def result_stores(body, expected):
    """The two reviewed callees copy the result pointer from r11 to rbx."""
    uses = [line for line in body if re.search(r"\b(?:rbx|ebx|bx|bl|bh)\b", line)]
    if (uses[:2] not in (["push rbx", "mov rbx,r11"],
                        ["mov QWORD PTR [rsp+0x70],rbx", "mov rbx,r11"])
            or uses[-1] != "pop rbx"):
        raise ValueError("unrecognized result pointer")
    widths = []
    for line in uses[2:-1]:
        match = re.fullmatch(r"(vmovsd QWORD|vmovups XMMWORD) PTR \[rbx(?:\+(0x[0-9a-f]+))?\],xmm\d+", line)
        if not match or int(match[2] or "0", 16) != sum(widths):
            raise ValueError("unexpected result access or noncontiguous stores")
        widths.append(WIDTH[match[1].split()[1]])
    if sum(widths) != expected:
        raise ValueError("wrong result width")
    return widths


def features(body, *, frame_pointer=False):
    scalar = Counter()
    stack = {"stack_loads": [0, 0], "stack_stores": [0, 0]}
    for line in body:
        op = line.split()[0]
        if op in SCALAR:
            scalar[op] += 1
        if op not in {"vmovups", "vmovsd", "vmovaps", "vmovq"}:
            continue
        mem = re.search(r"\b(\w+) PTR \[(r[bs]p)(?:[+-]0x[0-9a-f]+)?\]", line)
        if mem and (mem[2] == "rsp" or frame_pointer):
            stats = stack["stack_stores" if mem.start() == len(op) + 1 else "stack_loads"]
            stats[0] += 1
            stats[1] += WIDTH[mem[1]]
    return dict(instructions=len(body), scalar=dict(scalar), **stack)


def frame(body):
    """Fixed downward adjustment in the first eight instructions of these images."""
    fixed, align = 0, 1
    for line in body[:8]:
        if line.startswith("push "):
            fixed += 8
        elif line == "and rsp,0xffffffffffffffc0":
            align = 64
        elif match := re.fullmatch(r"sub rsp,(0x[0-9a-f]+)|lea rsp,\[rsp-(0x[0-9a-f]+)\]", line):
            fixed += int(match[1] or match[2], 16)
        elif line != "cmp rsp,r15" and re.match(r"\w+ rsp,", line):
            raise ValueError("unexpected stack adjustment")
    if not fixed:
        raise ValueError("missing prologue")
    return fixed, align


def archived_calls(arm, image, root):
    nm = (root / f"{arm}-nm.txt").read_text().splitlines()
    dump = (root / f"{arm}-objdump.txt").read_text().splitlines()
    # GNU objdump puts the original private path in the banner.
    fresh = _tool("objdump", "-dC", image)
    if (nm != _tool("nm", "-C", "--defined-only", image)
            or len(dump) < 3 or len(fresh) < 3 or dump[0] != fresh[0]
            or not dump[1].endswith(":     file format elf64-x86-64")
            or dump[2:] != fresh[2:]):
        raise ValueError("archived listing mismatch")
    other = CALLEE["B" if arm == "A" else "A"]
    if any(line.endswith(" " + other) for line in nm):
        raise ValueError("unexpected surviving boundary")
    return [int(line.split(":")[0], 16) for line in dump
            if "\tcall " in line and line.endswith(f"<{CALLEE[arm]}>")]


def inspect(arm, image, root):
    image = image.resolve(strict=True)
    digest = DIGESTS[arm]
    if sha256(image.read_bytes()).hexdigest() != digest:
        raise ValueError("unexpected image digest")
    archived = archived_calls(arm, image, root)
    target = CALLEE[arm]
    entry = _symbol(image, target)[0]
    exp = _symbol(image, EXP)[0]
    observed, rows = [], {}
    for name, stop in zip((CART, SCORE, target), ENDS[arm], strict=True):
        start, end, offset = _symbol(image, name)
        bias = start - offset
        code = instructions(image, digest, symbol=name, end_offset=stop - bias, operands=True)
        body = [text.split(" #")[0] for _, text in code.values()]
        if body[-1].split()[0] not in {"jmp", "ret"}:
            raise ValueError("unexpected code boundary")
        sites = calls(code, bias, target, entry)
        exps = calls(code, bias, EXP, exp)
        if (len(sites), len(exps)) != {CART: (2, 1), SCORE: (2, 0), target: (0, 2)}[name]:
            raise ValueError("unexpected call layout")
        observed.extend(sites)
        fixed, align = frame(body)
        # Only score::compute uses rbp as a frame pointer in these images.
        if name == SCORE and not re.fullmatch(r"lea rbp,\[rsp\+0x[0-9a-f]+\]", body[8]):
            raise ValueError("unrecognized score frame pointer")
        rows[name] = dict(entry=hex(start), stop=hex(stop), symbol_bytes=end-start,
                          code_bytes=stop-start, frame_bytes=fixed, alignment=align,
                          boundary_calls=list(map(hex, sites)), exp_calls=list(map(hex, exps)),
                          **features(body, frame_pointer=name == SCORE))
        if name == target:
            rows[name]["result_store_widths"] = result_stores(body, 64 if arm == "A" else 184)
    if sorted(observed) != archived:
        raise ValueError("unaccounted boundary call")
    return dict(sha256=digest, functions=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    print(json.dumps({"A": inspect("A", args.control, args.archive),
                      "B": inspect("B", args.candidate, args.archive)}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
