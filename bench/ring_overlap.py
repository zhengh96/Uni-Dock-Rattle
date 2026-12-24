"""RINGOVERLAP01. Feed the complete emitted field into the next controlled ring call."""
import argparse
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import tempfile

from bench.ring_geometry import Case, DRIVER, LIMIT, _decode, _flat, bits, reference


PROGRAM = "32f96cb3a2954a7d2a399633546ff98ddb50ee5af7d48554dd9cbc8532419327"
PLAN = "9231e2ff001af0d1a65840245a84d1bc9308d6c605b928fa153e799d2d272242"
ADAPTER = "7e1c8a30ba58733888a88225f4f7771c3fe2061d"
PHYSICS = "f0d43fccc21c8ffc3fab2c56f72d460703427f98"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rd3(cases, anchor, rows):
    points = cases[0].points
    lines = ["RD3 -8 -8 -8 8 8 8 0", "1 0 0 0 0", "32 0 0 6 0 2 0 0",
             "1", f"{len(points)} 0 0 0 0"]
    lines.extend(f"{x} {y} {z} 6 0 2 0 1" for x, y, z in points)
    lines.append(f"{int(anchor)} {len(rows)}")
    if anchor:
        x, y, z = points[0]
        lines.append(f"0 {x-1} {y} {z} 0.5 1")
    for row in rows:
        lines.append(" ".join(map(str, (len(row.ids), *row.ids, *row.target, 0, 0, 1, 2))))
    return " ".join(lines + ["0"]) + "\n"


def history(m):
    require(m in (5, 6), "unsupported panel")
    source = [(3, 0, 1), (1, 2, -1), (-1, 2, 1), (-3, 0, -1),
              (-1, -2, 0), (1, -2, 0), (4, -3, 2)]
    points = tuple(tuple(v*m/8 for v in p) for p in source[:m+1])
    cases = []
    offsets = [(1, 2, 2), (-2, 1, 2), (2, -2, 1), (2, 1, -2)]
    for step, (skip, delta) in enumerate(zip((m, 1, 0, m), offsets)):
        ids = tuple(k for k in range(m+1) if k != skip)
        target = tuple(sum(points[k][j] for k in ids)/m - d for j, d in enumerate(delta))
        cases.append(Case(points, ids[::-1] if step == 3 else ids, target))
    return cases


def write(case, old, delta, after):
    for k, (prior, change, observed) in enumerate(zip(old, delta, after, strict=True)):
        if k//3 in case.ids:
            require(bits(prior + change) == bits(observed), f"field addition {k}")
        else:
            require(bits(change) == 0 and bits(prior) == bits(observed), f"untouched field {k}")
    require((old[:3] != after[:3]) == (0 in case.ids), "unexpected shared-site field change")


def _initial(m):
    return [3.75, 5.625] + [0.]*(3*m+2)


def prefixes(cases, states, isolated):
    """Validate Search prefixes or the corresponding externally chained states."""
    require(len(cases) == 4 and len(states) == 5 and len(isolated) == 4, "incomplete history")
    start = _initial(len(cases[0].ids))
    require(states[0] == start, "wrong initial field")
    exact = list(map(Q, start))
    results = []
    for j, (case, delta, now) in enumerate(zip(cases, isolated, states[1:], strict=True), 1):
        previous = states[j-1]
        require(all(map(math.isfinite, now+delta)), "nonfinite prefix")
        require(bits(previous[0]+delta[0]) == bits(now[0]), "energy order")
        write(case, previous[1:], delta[1:], now[1:])
        energy, field = reference(case)
        local = [energy, *_flat(field)]
        error = max(abs(Q(x)-y) for x, y in zip(delta, local, strict=True))
        require(error <= LIMIT, "geometry deviation")
        exact = [x+y for x, y in zip(exact, local, strict=True)]
        total = max(abs(Q(x)-y) for x, y in zip(now, exact, strict=True))
        require(total <= j*LIMIT, "cumulative deviation")
        results.append(dict(site_zero_written=0 in case.ids, local_max=str(error), prefix_max=str(total)))
    return results


def request(case, old):
    head = [len(case.ids), *case.ids, *map(bits, case.target), bits(case.midpoint)]
    rows = []
    for field in ([0.]*len(old), old):
        words = head.copy()
        for i, p in enumerate(case.points):
            words.extend(map(bits, (*p, *field[3*i:3*i+3])))
        rows.append(" ".join(map(str, words)))
    return ("\n".join(rows)+"\n").encode("ascii")


def _run(exe, folder, raw):
    folder.mkdir()
    (folder/"request").write_bytes(raw)
    with (folder/"stdout").open("xb") as out, (folder/"stderr").open("xb") as err:
        try:
            p = subprocess.run([exe], input=raw, stdout=out, stderr=err, timeout=10)
        except subprocess.TimeoutExpired:
            (folder/"exit").write_text("timeout\n")
            raise
    (folder/"exit").write_text(f"{p.returncode}\n")


def _read(path):
    require(path.is_file() and not path.is_symlink(), "missing or linked evidence")
    return path.read_bytes()


def _history(out, pin, exe=None):
    report = dict(study="RINGOVERLAP01", program=pin, plan=PLAN, cases={}, records={})
    for m in (5, 6):
        cases = history(m)
        states, isolated = [_initial(m)], []
        for j, case in enumerate(cases, 1):
            name = f"{m}-{j}"
            folder = out/name
            old = states[-1]
            raw = request(case, old[1:])
            if exe is not None:
                _run(exe, folder, raw)
            keys = {"request", "stdout", "stderr", "exit"}
            require(folder.is_dir() and not folder.is_symlink() and
                    {p.name for p in folder.iterdir()} == keys, "incomplete site receipt")
            files = {k: _read(folder/k) for k in keys}
            require(files["request"] == raw, f"{name}: wrong incoming field")
            require(files["exit"] == b"0\n" and not files["stderr"], f"{name}: execution failed")
            lines = files["stdout"].split(b"\n")
            require(len(lines) == 3 and not lines[-1], f"{name}: incomplete response")
            delta, full = (_decode(row, len(old)) for row in lines[:2])
            require(bits(delta[0]) == bits(full[0]), f"{name}: energy changed")
            isolated.append(delta)
            # Only energy is folded here. Carry the actual field, never a predicted update.
            states.append([old[0]+full[0], *full[1:]])
            report["records"][name] = {k: sha256(v).hexdigest() for k, v in files.items()}
        report["cases"][str(m)] = prefixes(cases, states, isolated)
    return report


def _encode(data):
    return (json.dumps(data, sort_keys=True, indent=2)+"\n").encode()


def verify(out, pin, summary):
    raw = _read(out/"summary.json")
    require(sha256(raw).hexdigest() == summary, "wrong summary digest")
    report = _history(out, pin)
    require({p.name for p in out.iterdir()} == set(report["records"]) | {"summary.json"}, "inventory")
    require(raw == _encode(report), "changed field receipt")
    return report


def collect(program, out, pin):
    data = _read(program)
    require(sha256(data).hexdigest() == pin, "program digest")
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        exe = Path(tmp).resolve()/"probe"
        exe.write_bytes(data)
        exe.chmod(0o500)
        report = _history(out, pin, exe)
    raw = _encode(report)
    (out/"summary.json").write_bytes(raw)
    return sha256(raw).hexdigest()


def capture(build, out):
    require(_read(build/"exit") == b"0\n" and _read(build/"revision") == (ADAPTER+"\n").encode(),
            "unverified diagnostic build")
    files = build/"build"
    require(_read(files/"enum_probe/src/main.rt") == DRIVER.encode("ascii"), "driver mismatch")
    for name, digest in (
        ("objective.rs", "8c16e0e9af4a6ac62d3f5e5b78428556253cda237a4a4bc252b48df699e4c6c9"),
        ("lib.rt", "e7d8cd71bcf484c3f03dbe719948175128755f12b254ab38fc56ce81a84ca515"),
    ):
        require(sha256(_read(files/"physics/src"/name)).hexdigest() == digest, f"expected {PHYSICS}")
    program = build/"observed/enum_probe"
    verdict = files/"bazel-out/k8-fastbuild/bin/enum_probe/enum_probe.verdict"
    require(_read(program) == _read(verdict), "verdict differs")
    return collect(program, out, PROGRAM)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    run = modes.add_parser("capture")
    run.add_argument("build", type=Path)
    run.add_argument("out", type=Path)
    check = modes.add_parser("verify")
    check.add_argument("out", type=Path)
    check.add_argument("summary")
    args = parser.parse_args()
    if args.mode == "capture":
        print(capture(args.build, args.out))
    else:
        verify(args.out, PROGRAM, args.summary)
