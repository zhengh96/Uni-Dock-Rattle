"""Replay the unmodified numerical requests and a diagnostic restraint on each Astex target."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess

from bench.check_narrow import target


def with_anchor(request, center, strength, variance):
    lines = request.splitlines()
    fields = lines[0].split()
    if (fields[0] != "DOCK3" or len(fields) != 25 or fields[13] != "0"
            or fields[16] != "no" or lines[-2:] != ["0 0", "0"]):
        raise ValueError("expected plain one-ligand Astex input")
    fields[15:17] = ["1.0", "pos"]
    anchor = " ".join(map(str, (0, *center, strength, variance)))
    return "\n".join([" ".join(fields), *lines[1:-2], "1 0", anchor, "0", ""])


def poses(reply, atoms, heavy):
    lines = iter(reply.splitlines())
    name, item, count = next(lines, "").split()
    if (name, item) != ("poses", "0") or not 1 <= int(count) <= 10:
        raise ValueError("wrong reply header")

    def row(n):
        data = tuple(map(float, next(lines, "").split()))
        if len(data) != n or not all(map(math.isfinite, data)):
            raise ValueError("bad row")
        return data

    last = -math.inf
    result = []
    for _ in range(int(count)):
        fields = row(21)
        coords = [row(3) for _ in range(atoms)]
        for _ in range(heavy):
            row(5)
        rank = fields[0] + fields[20]
        if fields[18] != heavy or next(lines, "") != "none" or rank < last:
            raise ValueError("unexpected topology, postprocessing or rank order")
        last = rank
        result.append((coords[0], fields[20]))
    if next(lines, None) is not None:
        raise ValueError("extra pose")
    return result


def evaluate(rows, center, strength, variance):
    errors = []
    for xyz, actual in rows:
        delta = [v-c for v, c in zip(xyz, center, strict=True)]
        expected = target((strength, variance, *delta))[0]
        if not math.isclose(expected, actual, rel_tol=1.e-12, abs_tol=4*math.ulp(0.)):
            raise ValueError(f"reported bias {actual} differs from {expected}")
        errors.append(abs(actual-expected))
    if not any(bias for _, bias in rows):
        raise ValueError("inactive restraint")
    return {"count": len(rows), "max_absolute": max(errors)}


def replay(binary, panel, out):
    out.mkdir()

    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    report = {"binary": digest(binary), "cases": {}}
    for key, atoms, heavy in (("1G9V", 47, 25), ("1S19", 70, 30), ("2BSM", 45, 27)):
        original = panel/key/"plain"
        raw = (original/"request").read_text()
        results = report["cases"][key] = {}

        def run(tag, request):
            d = out/key/tag
            d.mkdir(parents=True)
            (d/"request").write_text(request)
            with (d/"response").open("wb") as stdout, (d/"stderr").open("wb") as stderr:
                proc = subprocess.run([binary], input=request.encode(), stdout=stdout,
                                      stderr=stderr, timeout=240)
            (d/"status").write_text(str(proc.returncode)+"\n")
            proc.check_returncode()
            return (d/"response").read_text()

        plain = run("plain", raw)
        if (out/key/"plain/response").read_bytes() != (original/"response").read_bytes():
            raise ValueError(f"{key} changed plain reply")
        ref = poses(plain, atoms, heavy)
        results["plain"] = {"count": len(ref), "request": digest(original/"request")}
        x, y, z = ref[0][0]
        for tag, args in (("local", ((x+1., y, z), -1., 4.)),
                          ("wide", ((0., 2.**512, 0.), 1., 2.**1022))):
            response = run(tag, with_anchor(raw, *args))
            results[tag] = evaluate(poses(response, atoms, heavy), *args)
        print(key, results, flush=True)
    if report["binary"] != digest(binary):
        raise ValueError("changed executable")
    (out/"report.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("binary", "panel", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    replay(args.binary.resolve(strict=True), args.panel, args.out)
