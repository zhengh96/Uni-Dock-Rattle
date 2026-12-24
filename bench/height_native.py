"""Exposed single-penalty RD3 cases on three pinned native enum_probe images."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
from io import StringIO
import json
import math
from pathlib import Path
import platform
from typing import NamedTuple

from bench.cartesian_enumeration import Case as Probe, _atoms, _box, _line, exact_contacts
from bench.check_alignment import floating, word
from bench.fold_check import PI, rounded
from bench.offset_native import collect, manifest, sha
from ud2.protocol import write_batch


BUILDS = (
    ("9af70e24682060edbe133283dfe5a1e4887a6630", "2146c016628d71e1e486f02333e2616b116a7d2d08acae29f429a3e7ae141271"),
    ("ddef691804930e1252831f94685a9dc06862f735", "7d2b6bca7c2d0b9dca0906c6a799c6da4758632cd160e4feb2538eb5918c888a"),
    ("f9fa287625f1f2db35c4053abe5a759ab62be96b", "f36b864770edbcfb763a0740cd4d12e4c2b6e3a09c174e0ab525262878f5dfdf"),
)
DEVELOPMENT = {
    "ddef691": "597828f3f05efdb58d05ef04c2d5bda1b5296fa510c7294334cbc84cdfdd2725",
    "f9fa287": "d70f34fdb7531ad99ea275d0fb0d68ce6ed0ed49bd12dd061c43f430671ec8a0",
}
CONTROLS = (-5, -3, -1, 1, 3, 5)
M = math.ulp(0.)
REQUESTS = "7bb2f0a4ce4ef4c118adc3107103c4700ff679681b8cb1662f1598f49085a739"


# Case fields, roster and exact rational reference from d050156:bench/height_review.py.
class Case(NamedTuple):
    exponent: int
    shift: int
    k: int
    side: int = 1
    kind: int = 0


def roster():
    return [Case(-1074, b, k, s, kind) for b in (-1, 0, 1) for k in (3, 5)
            for s in (1, -1) for kind in (0, 1)] + [
        Case(e, b, 2) for e in (-538, -537, -536, -514, -513, -512, -22) for b in (-1, 0, 1)]


class Reference(NamedTuple):
    active: bool
    height: float
    rise: float
    subtotal: float
    weighted: float
    dz: float


def reference(case, unit=1.):
    if case not in roster():
        raise ValueError("outside the synthetic roster")
    if unit not in (1., 2.**-480):
        raise ValueError("unexpected height scale")
    tau = F(1, 2**-case.exponent)
    length = 2 + case.shift*tau
    z = case.k*tau
    t = z/length
    lo = t - t**3/3 - tau
    hi = lo + t**5/5
    if hi <= 0:
        return Reference(False, 0., 0., 0., 0., 0.)
    if lo <= 0:
        raise ValueError("unresolved side")
    width_lo, width_hi = (p/(case.kind+2) - tau for p in PI)
    amplitude = 2**23
    slope = amplitude * length / (length**2 + z**2)
    energy_lo, energy_hi = amplitude*lo/width_hi, amplitude*hi/width_lo
    return Reference(True, rounded(lo, hi), rounded(lo/F(unit), hi/F(unit)),
                     rounded(2*energy_lo, 2*energy_hi), rounded(energy_lo, energy_hi),
                     case.side*rounded(slope/width_hi, slope/width_lo))


def _request(name, box, mol, grid):
    receptor = _line(14.)
    contacts = exact_contacts(box, receptor, mol)
    if contacts.heavy != (0,) or contacts.pairs or contacts.inter or contacts.intra:
        raise ValueError("unexpected contact")
    stream = StringIO()
    write_batch(stream, box, receptor, [mol])
    return Probe(name, box, receptor, mol, grid, (grid,)*mol.size), stream.getvalue().encode("ascii")


def check_words(case, raw):
    """Independently convert RD3 decimal tokens to rationals before rounding."""
    rows = raw.decode("ascii").splitlines()
    coords = [token for row in rows[5:9] for token in row.split()[:3]]
    tokens = rows[12].split()
    if tokens[:5] != ["0", "1", "2", "3", str(case.kind)]:
        raise ValueError("changed penalty")
    tau = F(1, 2**-case.exponent)
    b = case.shift*tau
    expected = (0, 1, 0, 0, b, 0, 1, b, 0, 1, -2, case.side*case.k*tau, tau, 2**24)
    if [word(float(F(t))) for t in coords + tokens[5:]] != list(map(word, expected)):
        raise ValueError("RD3 decimal changed an input word")


def packet(case):
    tau = 2.**case.exponent
    b = case.shift*tau
    mol = _atoms((0., 1., 0.), (0., b, 0.), (1., b, 0.), (1., -2., case.side*case.k*tau))
    mol.bonds = [(0, 1, 1), (1, 2, 1), (2, 3, 1)]
    mol.penalties = [(0, 1, 2, 3, case.kind, tau, 2.**24)]
    probe, raw = _request(f"case-{roster().index(case):02}", _box(32.), mol, True)
    check_words(case, raw)
    return probe, raw


def control(n):
    # Put the y wall at zero so its exact cost in units of M identifies |n|.
    box = dict(_box(32.), size_y=2., center_y=-math.copysign(1., n), size_z=8192.)
    return _request(f"wall-{n:+d}", box, _atoms((0., n*M, 0.)), False)


def wall_ok(n, values):
    expected = (10*abs(n)*M, 0., math.copysign(10., n), 0.)
    return list(map(word, values)) == list(map(word, expected))


def _error(actual, ideal):
    if not math.isfinite(actual):
        raise ValueError("nonfinite field")
    if word(actual) == word(ideal):
        category = "match"
    elif actual == ideal:
        category = "signed-zero"
    elif not actual or not ideal:
        category = "lost" if not actual else "extra"
    else:
        category = "sign" if (actual < 0) != (ideal < 0) else "different"

    def rank(x):
        return -word(-x) if x < 0 else word(abs(x))

    return {"actual": word(actual), "ideal": word(ideal), "class": category,
            "delta": rank(actual) - rank(ideal)}


def compare(case, energy, dz):
    ref = reference(case)
    tau = 2.**case.exponent
    length, z = 2. + case.shift*tau, case.k*tau
    span = math.pi/(2 + case.kind) - tau
    last = (1. / (z*z + length*length)) * -length
    rate = -case.side * 2.**24 / span if ref.active else 0.
    staged_dz = 0. + (.5 * rate) * last
    return dict(case=case, active=ref.active, energy=_error(energy, ref.weighted),
                subtotal=word(ref.subtotal), half_subtotal=word(.5*ref.subtotal),
                dz=_error(dz, ref.dz), staged_dz=word(staged_dz),
                dz_close=math.isclose(dz, ref.dz, rel_tol=4e-15, abs_tol=0.))


def development(path, build):
    raw = path.read_bytes()
    if sha(raw) != DEVELOPMENT[build]:
        raise ValueError("unrecognized development report")
    rows = json.loads(raw)["rows"]
    for case, row in zip(roster(), rows, strict=True):
        unit = floating(row["unit"])
        ref = reference(case, unit)
        ideal = {k: word(v) for k, v in ref._asdict().items() if k != "active"}
        if row["case"] != list(case) or ref.active is not row["active"] or ideal != row["ideal"]:
            raise ValueError("development roster or reference differs")
        actual = row["actual"]
        span = math.pi/(2 + case.kind) - 2.**case.exponent
        subtotal = (2**24 * floating(actual["rise"]) / span) * unit
        if word(subtotal) != actual["subtotal"] or word(.5*subtotal) != actual["weighted"]:
            raise ValueError("inconsistent development rounding")
    return rows


def image(job, revision, expected):
    probe = (job/"observed/enum_probe").read_bytes()
    verdict = job/"project/bazel-out/k8-fastbuild/bin/enum_probe/enum_probe.verdict"
    if ((job/"revision").read_bytes() != (revision+"\n").encode()
            or (job/"exit").read_bytes() != b"0\n" or not probe.startswith(b"\x7fELF")
            or sha(probe) != expected or verdict.read_bytes() != probe):
        raise ValueError("wrong build, executable or verdict")
    return probe


def requests():
    packets = [packet(c) for c in roster()] + [control(n) for n in CONTROLS]
    if sha(manifest(packets)) != REQUESTS:
        raise ValueError("changed RD3 roster")
    return packets


def summarize(rows, controls):
    if len(rows) != len(roster()) or len(controls) != len(CONTROLS):
        raise ValueError("missing or extra records")
    valid = [r for r in rows if r["status"] == "ok"]
    walls = sum(r["status"] == "ok" and r["correct"] for r in controls)
    fields = {name: Counter(r[name]["class"] if r["status"] == "ok" else r["status"]
                            for r in rows) for name in ("energy", "dz")}
    failures = len(valid) != len(rows) or walls != len(CONTROLS)
    mismatch = any(counts["match"] != len(rows) for counts in fields.values())
    return dict(**fields, exit=2 if failures else int(mismatch), controls_ok=walls,
                validated=len(valid), dz_close=sum(r["dz_close"] for r in valid),
                half_subtotal_matches=sum(r["half_subtotal"] == r["energy"]["actual"] for r in valid),
                staged_dz_matches=sum(r["staged_dz"] == r["dz"]["actual"] for r in valid))


def observe(folder, raw, packets, dev):
    folder.mkdir()
    binary = (folder/"enum_probe").absolute()
    binary.write_bytes(raw)
    binary.chmod(0o500)
    if binary.read_bytes() != raw:
        raise ValueError("changed private probe")
    rows, controls = [], []
    cases = roster()
    for index, (probe, data) in enumerate(packets):
        row = collect(binary, probe, data, folder/probe.name)
        if index < len(cases):
            rows.append(row)
            row.update(case=cases[index])
            if row["status"] == "ok":
                values = row["observed"]
                row.update(compare(cases[index], values[0], values[12]))
                if dev is not None:
                    actual = dev[index]["actual"]
                    row["development"] = {k: actual[k] for k in ("weighted", "subtotal", "dz")}
                    row["agrees"] = (word(values[0]) == actual["weighted"]
                                     and word(values[12]) == actual["dz"])
        else:
            controls.append(row)
            n = CONTROLS[index-len(cases)]
            row.update(n=n, correct=row["status"] == "ok" and wall_ok(n, row["observed"]))
    if binary.read_bytes() != raw:
        raise ValueError("probe changed during observations")
    counts = summarize(rows, controls)
    if dev is not None:
        counts["development_matches"] = sum(r.get("agrees", False) for r in rows)
    return dict(counts=counts, rows=rows, controls=controls)


def _utc():
    return datetime.now(timezone.utc).isoformat()


def run(jobs, dest, logs=None):
    dest.mkdir(mode=0o700)
    plan = dict(started_utc=_utc(), python=platform.python_version(), machine=platform.machine(),
                builds=BUILDS, development=DEVELOPMENT if logs else {}, requests_sha256=REQUESTS,
                analysis_sha256=sha(Path(__file__).read_bytes()))
    (dest/"start.json").write_text(json.dumps(plan, indent=2)+"\n")
    try:
        packets = requests()
        (dest/"requests.json").write_bytes(manifest(packets))
        images = [image(job, *build) for job, build in zip(jobs, BUILDS, strict=True)]
        dev = {}
        if logs:
            for key in DEVELOPMENT:
                dev[key] = development(logs/f"{key}-final.json", key)
        summaries = {}
        for job, (revision, expected), raw in zip(jobs, BUILDS, images, strict=True):
            key = revision[:7]
            result = observe(dest/key, raw, packets, dev.get(key))
            if image(job, revision, expected) != raw:
                raise ValueError("source probe changed during replay")
            result.update(revision=revision, probe_sha256=expected, requests_sha256=REQUESTS)
            (dest/key/"report.json").write_text(json.dumps(result, allow_nan=False, indent=2)+"\n")
            summaries[key] = result["counts"]
        (dest/"summary.json").write_text(json.dumps(summaries, indent=2)+"\n")
        return summaries
    except (ValueError, OSError) as error:
        (dest/"failure.txt").write_text(f"{type(error).__name__}: {error}\n")
        raise
    finally:
        (dest/"ended_utc").write_text(_utc()+"\n")
        lines = [f"{sha(p.read_bytes())}  {p.relative_to(dest)}\n"
                 for p in sorted(dest.rglob("*")) if p.is_file()]
        (dest/"inventory.sha256").write_text("".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs", nargs=3, type=Path, help="domain, height and scale build roots in order")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--development", type=Path, help="also check both historical development reports")
    args = parser.parse_args()
    result = run(args.jobs, args.destination, args.development)
    print(sha((args.destination/"inventory.sha256").read_bytes()))
    print(json.dumps(result))
    raise SystemExit(max(row["exit"] for row in result.values()))
