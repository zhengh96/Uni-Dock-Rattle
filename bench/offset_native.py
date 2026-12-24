"""Replay the synthetic offset differential with a caller-pinned native probe."""

import argparse
from datetime import datetime, timezone
import hashlib
from io import StringIO
import json
import math
from pathlib import Path
import subprocess

from bench.cartesian_enumeration import (
    Case, _atoms, _box, _line, check_report, check_rows, exact_contacts,
)
from bench.offset_review import cases, oracle
from ud2.protocol import write_batch


def sha(data):
    return hashlib.sha256(data).hexdigest()


def requests():
    panel, exclusions = [], {}
    for name, row in cases().items():
        if row.weight != .5:
            exclusions[name] = "probe fixes the strain weight at 1/2"
            continue
        mol = _atoms((0., row.a, 0.), (0., 0., 0.), (row.length, 0., 0.),
                     (row.length, -row.h, row.z))
        mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
        mol.penalties = [(0, 1, 2, 3, row.kind, row.tau, row.share)]
        for grid in (True, False):
            pocket = _box(32.)
            if not grid:
                # Exceed the u32 tick range, leaving all four atoms inside the box.
                pocket["size_y"] = max(8192., 4*row.h)
            if any(abs(x) >= pocket[f"size_{axis}"]/2 for atom in mol.atoms
                   for axis, x in zip("xyz", atom.xyz, strict=True)):
                if grid:
                    exclusions[name] = "scan only, the grid box would add a wall term"
                    continue
                raise ValueError(f"{name}: scan would add a wall term")
            case = Case(name, pocket, _line(14.), mol, grid, (grid,)*4)
            contacts = exact_contacts(pocket, case.receptor, mol)
            if contacts.heavy != (0,) or contacts.pairs or contacts.inter or contacts.intra:
                raise ValueError(f"{name}: unexpected contact topology")
            data = StringIO()
            write_batch(data, pocket, case.receptor, [mol])
            panel.append((case, data.getvalue().encode("ascii")))
    return panel, exclusions


def route(case):
    return "grid" if case.grid else "scan"


def manifest(panel):
    rows = [(case.name, route(case), sha(raw)) for case, raw in panel]
    return (json.dumps(rows, separators=(",", ":"))+"\n").encode("ascii")


def differences(reference, observed):
    sign, magnitude = [], []
    for i, (x, y) in enumerate(zip(reference, observed, strict=True)):
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("nonfinite field")
        if (x > 0) - (x < 0) != (y > 0) - (y < 0):
            sign.append(i)
        if not math.isclose(x, y, abs_tol=2.e-14, rel_tol=2.e-14):
            magnitude.append(i)
    return dict(sign=sign, magnitude=magnitude)


def collect(binary, case, data, folder):
    folder.mkdir()
    (folder/"request").write_bytes(data)
    try:
        proc = subprocess.run([binary], input=data, capture_output=True, timeout=30, cwd=folder)
        code, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as error:
        code, out, err = "timeout", error.stdout or b"", error.stderr or b""
    (folder/"stdout").write_bytes(out)
    (folder/"stderr").write_bytes(err)
    (folder/"exit").write_text(str(code)+"\n")
    row = dict(exit=code, request=sha(data), stdout=sha(out), stderr=sha(err))
    if code != 0:
        # The probe has already parsed RD3 and printed the route and roster
        # when it rejects a nonfinite final gradient.
        prefix = f"grid {int(case.grid)}\nheavy 0\npairs".encode("ascii")
        if code == 2 and err == b"nonfinite gradient\n" and out == prefix:
            return dict(row, status="nonfinite-gradient")
        return dict(row, status="timeout" if code == "timeout" else "failed")
    try:
        observed = check_report(case, out.decode("ascii"))
        check_rows(case, err.decode("ascii"))
    except ValueError as error:
        return dict(row, status="invalid", reason=str(error))
    return dict(row, status="ok", observed=observed)


def panel(program, verdict, expected, dest, requests_sha256=None):
    dest.mkdir(mode=0o700)
    (dest/"started_utc").write_text(datetime.now(timezone.utc).isoformat()+"\n")
    packets, exclusions = requests()
    index = manifest(packets)
    (dest/"requests.json").write_bytes(index)
    if requests_sha256 is not None and sha(index) != requests_sha256:
        raise ValueError("wrong request set")
    raw = program.read_bytes()
    if sha(raw) != expected or raw != verdict.read_bytes() or not raw.startswith(b"\x7fELF"):
        raise ValueError("program or verdict identity mismatch")
    binary = (dest/"enum_probe").absolute()
    binary.write_bytes(raw)
    binary.chmod(0o500)
    if sha(binary.read_bytes()) != expected:
        raise ValueError("private probe copy changed")

    rows, failed, unequal = {}, [], []
    inputs = cases()
    for case, request in packets:
        key = case.name
        if key not in rows:
            e, *gradient = oracle(inputs[key])
            rows[key] = {"reference": (.5*e, *gradient)}
        row = rows[key]
        name = f"{key}-{route(case)}"
        result = collect(binary, case, request, dest/name)
        row[route(case)] = result
        if result["status"] != "ok":
            failed.append(name)
            continue
        result.update(differences(row["reference"], result["observed"]))
    for key, row in rows.items():
        row["routes_equal"] = None
        if all(row.get(r, {}).get("status") == "ok" for r in ("grid", "scan")):
            words = [tuple(x.hex() for x in row[r]["observed"]) for r in ("grid", "scan")]
            row["routes_equal"] = words[0] == words[1]
            if not row["routes_equal"]:
                unequal.append(key)
    if binary.read_bytes() != raw or program.read_bytes() != raw or verdict.read_bytes() != raw:
        raise ValueError("probe identity changed during replay")
    report = dict(probe_sha256=expected, requests_sha256=sha(index),
                  analysis_sha256=sha(Path(__file__).read_bytes()), requests=len(packets),
                  exclusions=exclusions, failures=failed, route_mismatch=unequal, rows=rows)
    (dest/"summary.json").write_text(json.dumps(report, allow_nan=False, indent=2)+"\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("verdict", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("dest", type=Path)
    parser.add_argument("--requests-sha256")
    args = parser.parse_args()
    report = panel(args.program, args.verdict, args.sha256, args.dest, args.requests_sha256)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}))
    if report["failures"] or report["route_mismatch"]:
        raise SystemExit(2)
