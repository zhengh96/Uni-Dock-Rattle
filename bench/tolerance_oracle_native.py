"""UDR-TOL01 native observation against immutable synthetic RD3 requests."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
from io import StringIO
import json
import math
from pathlib import Path
import platform

from bench.cartesian_enumeration import Case, _atoms, _box, _line, exact_contacts
from bench.offset_native import collect, differences, sha
from bench.tolerance_oracle import rays, cross, dot
from ud2.protocol import write_batch


EXPECTED = "86484a20851dc16a5389a9583f4f7d864a63a2952fed8ec8f72cd48e4bf486e9"
ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("bench/tolerance_oracle_native.py", "bench/tolerance_oracle.py",
           "bench/offset_native.py", "bench/offset_review.py", "bench/fold_check.py",
           "bench/cartesian_enumeration.py", "bench/check_alignment.py", "bench/near64.py",
           "ud2/dms.py", "ud2/protocol.py", "scripts/dev_dialect.py")


def stratum(row):
    if row["status"] == "unresolved" or row["reference"] is None:
        return "unresolved"
    if row["frame"] == "skip":
        return "skip"
    p, v, r = rays(row["points"])
    q, t = dot(v, v), dot(cross(p, r), v)
    x = q*dot(p, r) - dot(p, v)*dot(r, v)
    inside = (1 <= q <= 4 and -4096 <= x <= -Q(1, 8) and abs(t) < 2
              and q*t*t*2**40 <= x*x and row["share"] <= 2**24)
    return "local" if inside else "outside"


def compare(row, observed):
    if len(observed) != 13 or not all(map(math.isfinite, observed)):
        raise ValueError("invalid Cartesian field")
    target = row["reference"]
    if target is None or row["status"] == "unresolved":
        return dict(effect="unresolved")
    result = differences(target, observed)
    errors = []
    for x, y in zip(target, observed, strict=True):
        scale = max(abs(x), abs(y))
        absolute = abs(x-y)
        relative = float(abs(Q(x)-Q(y))/Q(scale)) if scale else 0.
        errors.append(dict(equal=x == y, absolute=absolute if math.isfinite(absolute) else None,
                           relative=relative))
    if row["frame"] == "skip":
        effect = "nonzero-skip" if any(observed) else "skipped-zero"
    elif row["status"] == "flat":
        effect = "extra-rise" if any(observed) else "compatible-flat"
    elif not any(target[1:]):
        effect = "unresolved"
    elif not any(observed[1:]):
        effect = "lost-slope"
    else:
        projection = sum(Q(x)*Q(y) for x, y in zip(target[1:], observed[1:], strict=True))
        effect = ("reversed" if projection < 0 else
                  "orthogonal" if projection == 0 else "compatible-active")
    return dict(result, effect=effect, errors=errors,
                positive_energy_lost=target[0] > 0 and observed[0] == 0)


def frozen(source):
    raw = source.read_bytes()
    if sha(raw) != EXPECTED:
        raise ValueError("unexpected frozen TOL01 manifest")
    rows = json.loads(raw)["rows"]
    root = source.parent
    if source.is_symlink() or {p.name for p in root.iterdir()} != {*rows, source.name}:
        raise ValueError("changed roster")
    packets = {}
    for key, row in rows.items():
        path = root/key
        request = path/"request"
        if path.is_symlink() or set(path.iterdir()) != {request} or request.is_symlink():
            raise ValueError(f"{key}: expected one ordinary request")
        payload = request.read_bytes()
        if sha(payload) != row["request_sha256"]:
            raise ValueError(f"{key}: changed request")
        mol = _atoms(*row["points"])
        mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
        mol.penalties = [(0, 1, 2, 3, row["kind"], row["tolerance"], row["share"])]
        grid = row["grid"]
        box = _box(32.)
        if not grid:
            box["size_y"] = 4*abs(row["points"][-1][1])
        case = Case(key, box, _line(14.), mol, grid, (grid,)*4)
        data = StringIO()
        write_batch(data, box, case.receptor, [mol])
        if data.getvalue().encode("ascii") != payload:
            raise ValueError(f"{key}: metadata and packet disagree")
        if any(abs(x) > box[f"size_{axis}"]/2 for point in row["points"]
               for axis, x in zip("xyz", point, strict=True)):
            raise ValueError(f"{key}: active wall")
        contacts = exact_contacts(box, case.receptor, mol)
        if contacts.heavy != (0,) or contacts.pairs or contacts.inter or contacts.intra:
            raise ValueError(f"{key}: unexpected contact")
        packets[key] = case, payload
    return raw, rows, packets


def summarize(rows):
    counts = Counter(r["effect"] for r in rows.values())
    alarms = [key for key, row in rows.items() if row.get("magnitude")]
    lost = [key for key, row in rows.items() if row.get("positive_energy_lost")]
    sign = [key for key, row in rows.items() if row.get("sign")]
    if counts["rejected"]:
        code = 2
    elif alarms or any(counts[k] for k in ("lost-slope", "reversed", "extra-rise", "nonzero-skip")):
        code = 1
    elif counts["unresolved"] or counts["orthogonal"]:
        code = 3
    else:
        code = 0
    return dict(exit=code, counts=dict(counts), magnitude=alarms, positive_energy_lost=lost, sign=sign)


def observe(source, program, verdict, expected, dest):
    raw, targets, packets = frozen(source)
    (dest/"expected.json").write_bytes(raw)
    image = program.read_bytes()
    if not image.startswith(b"\x7fELF") or sha(image) != expected or verdict.read_bytes() != image:
        raise ValueError("unverified native executable")
    binary = (dest/"enum_probe").absolute()
    binary.write_bytes(image)
    binary.chmod(0o500)
    if binary.read_bytes() != image:
        raise ValueError("private probe copy changed")
    attempts = dest/"attempts"
    attempts.mkdir()
    rows = {}
    for key, (case, data) in packets.items():
        target = targets[key]
        observation = collect(binary, case, data, attempts/key)
        observation.update(stratum=stratum(target), frame=target["frame"], target=target["status"])
        if observation["status"] == "ok":
            observation.update(compare(target, observation["observed"]))
        else:
            observation.update(effect="rejected")
        rows[key] = observation
    if any(path.read_bytes() != image for path in (binary, program, verdict)):
        raise ValueError("executable identity changed")
    grouped = {s: summarize({k: v for k, v in rows.items() if v["stratum"] == s})
               for s in ("local", "outside", "skip", "unresolved")}
    return dict(summarize(rows), expected_sha256=EXPECTED, probe_sha256=expected,
                strata=grouped, rows=rows)


def run(source, program, verdict, expected, dest):
    dest.mkdir(mode=0o700)
    start = datetime.now(timezone.utc).isoformat()
    inputs = dict(started_utc=start, expected_sha256=EXPECTED, probe_sha256=expected,
                  platform=platform.machine(), python=platform.python_version())
    (dest/"start.json").write_text(json.dumps(inputs)+"\n")
    try:
        for name in SOURCES:
            path = dest/"source"/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT/name).read_bytes())
        result = observe(source, program, verdict, expected, dest)
        (dest/"summary.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        return result
    except (ValueError, OSError) as error:
        (dest/"failure.txt").write_text(f"{type(error).__name__}: {error}\n")
        raise
    finally:
        (dest/"ended_utc").write_text(datetime.now(timezone.utc).isoformat()+"\n")
        inventory = [f"{sha(p.read_bytes())}  {p.relative_to(dest)}\n"
                     for p in sorted(dest.rglob("*")) if p.is_file()]
        (dest/"inventory.sha256").write_text("".join(inventory))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("expected_json", "program", "verdict"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("sha256")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    report = run(args.expected_json, args.program, args.verdict, args.sha256, args.destination)
    print(sha((args.destination/"inventory.sha256").read_bytes()))
    print(json.dumps({k: v for k, v in report.items() if k not in ("rows", "strata")}))
    raise SystemExit(report["exit"])
