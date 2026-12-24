"""RINGDOCK01. Controlled one-ligand production replay, with no coordinates in the summary."""
import argparse
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import tempfile


PLAN = "84588b99eeb5f8aeb3e0525a80c254c23b9c3f94c5d353bb2b6d610acca276d6"
SOURCE = "31242398d6d6d95c8849455b97bb16b09eee143a2769a58dc6a58c8ce5d50275"
BUILDS = {
    "baseline": ("141340b8bb19c2dba866c2dd59d9b3a1b854a86c",
                 "900714f927e82965b5fe080bb371f852f47481e073e91d404bf7f976fb2332df"),
    "candidate": ("f0d43fccc21c8ffc3fab2c56f72d460703427f98",
                  "f6061b6fc9f93e21a53d7c32d4ae691d27bf5ab17d3f9e07f9c050f01986a452"),
}
VERDICT = "bazel-out/k8-fastbuild/bin/dock/dock.verdict"
IDS = (7, 8, 9, 10, 12, 11)
HEADER = b"DOCK3 1 1234567 1 2 6 1 0 0 1.0 5.0 1 1 0 0.0 0.3 align 30.0 3.0 1.0 0 0 0 0 0\n"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    require(path.is_file() and not path.is_symlink(), f"expected regular {path.name}")
    return path.read_bytes()


def source_digest(project):
    entries = []
    for name in ("dock", "gaussian", "kernel", "physics"):
        base = project/name
        require(base.is_dir() and not base.is_symlink(), f"missing {name} sources")
        for p in base.rglob("*"):
            require(not p.is_symlink(), "linked source")
            if not p.is_dir():
                entries.append(p.relative_to(project).as_posix())
    return digest("".join(f"{digest(read(project/k))}  {k}\n" for k in sorted(entries)).encode())


def image(role, root, pin):
    revision, sources = BUILDS[role]
    require(read(root/"exit") == b"0\n", f"{role}: unsuccessful build")
    require(read(root/"revision") == (revision+"\n").encode(), f"{role}: revision")
    require(source_digest(root/"project") == sources, f"{role}: source inventory")
    manifest = {}
    for row in read(root/"observed/binary.sha256").decode("ascii").splitlines():
        sha, _, path = row.partition("  ")
        require(path and path not in manifest and len(sha) == 64
                and all(c in "0123456789abcdef" for c in sha), f"{role}: malformed manifest")
        manifest[path] = sha
    require(manifest.get(VERDICT) == pin, f"{role}: verdict record")
    raw = read(root/"observed/dock")
    require(raw.startswith(b"\x7fELF") and digest(raw) == pin and raw == read(root/"project"/VERDICT),
            f"{role}: program or verdict digest")
    return raw


@dataclass(frozen=True)
class Panel:
    atoms: int
    heavy: int
    target: tuple
    packets: dict


def prepare(raw):
    """Read only the locked, line-oriented Astex export. Keep its graph bytes intact."""
    require(digest(raw) == SOURCE, "wrong plain request digest")
    rows = raw.splitlines(keepends=True)
    require(rows[0].startswith(b"DOCK3 ") and rows[1].startswith(b"RD3 ") and
            rows[-2:] == [b"0 0\n", b"0\n"], "expected no anchors, rings or selected poses")
    cursor = 3+sum(map(int, rows[2].split()))
    require(rows[cursor] == b"1\n", "expected one ligand")
    n, bonds, rotors, exclusions, penalties = map(int, rows[cursor+1].split())
    start = cursor+2
    require(start+n+bonds+rotors+exclusions+penalties == len(rows)-2 and n > max(IDS),
            "unexpected ligand inventory")
    atoms = [r.split() for r in rows[start:start+n]]
    require(all(len(a) == 8 for a in atoms), "atom syntax")
    heavy = sum(int(a[5]) != 0 for a in atoms)
    require(all(int(atoms[i][5]) and int(atoms[i][3]) > 1 and atoms[i][7] == b"1" for i in IDS),
            "expected aromatic heavy sites")
    edges = {frozenset(map(int, r.split())) for r in rows[start+n:start+n+bonds]}
    require(all(frozenset(pair) in edges for pair in zip(IDS, IDS[1:]+IDS[:1])), "broken cycle")
    shift = (Q(1, 4), -Q(1, 8), Q(3, 8))
    target = tuple(float(sum(Q(float(atoms[i][j])) for i in IDS)/6 + shift[j]) for j in range(3))
    record = " ".join(map(str, (6, *IDS, *target, 1, 2, 3, 1.0))).encode("ascii")
    body = b"".join(rows[1:-2]) + b"0 1\n" + record + b"\n0\n"
    return Panel(n, heavy, target, dict(align=HEADER+body, no=HEADER.replace(b" align ", b" no ")+body,
                                        empty=HEADER+b"".join(rows[1:])))


def pose(raw, panel):
    rows = raw.split(b"\n")
    require(len(rows) == panel.atoms+panel.heavy+4 and rows[0] == b"poses 0 1" and
            rows[-2:] == [b"none", b""], "expected one full pose without postprocessing")

    def values(line, size):
        v = tuple(map(float, line.split()))
        require(len(v) == size and all(map(math.isfinite, v)), "nonfinite or missing field")
        return v

    scores = values(rows[1], 21)
    require(scores[18] == panel.heavy, "heavy count")
    xyz = [values(r, 3) for r in rows[2:2+panel.atoms]]
    for row in rows[2+panel.atoms:-2]:
        values(row, 5)
    return tuple(tuple(map(Q, xyz[i])) for i in IDS), scores[19], scores[20]


def energy(points, target, precision):
    """Squared alignment via three signed projected areas and the raw normal."""
    edges = tuple(zip(points, points[1:]+points[:1]))
    area = [sum(a[i]*b[j]-a[j]*b[i] for a, b in edges) for i, j in ((1, 2), (2, 0), (0, 1))]
    square = sum(x*x for x in area)
    require(square >= Q(1e-6)**2, "inactive polygon")
    alignment = sum(k*x for k, x in enumerate(area, 1))**2/(14*square)
    d2 = sum((sum(axis)/6 - Q(t))**2 for axis, t in zip(zip(*points), target, strict=True))

    def dec(q):
        return Decimal(q.numerator)/Decimal(q.denominator)

    with localcontext() as ctx:
        ctx.prec = precision
        return -9*dec(alignment)/(1 + (3*(dec(d2).sqrt()-1)).exp())


def compare(panel, outputs):
    require(outputs.keys() == BUILDS.keys(), "missing or extra build")
    for arm in outputs.values():
        require(arm.keys() == panel.packets.keys(), "missing or extra mode")
    require(outputs["baseline"] == outputs["candidate"], "different complete responses")
    errors, coords = {}, {}
    for mode, raw in outputs["baseline"].items():
        points, ring, bias = pose(raw, panel)
        coords[mode] = points
        if mode == "empty":
            require(ring == bias == 0, "unexpected empty alignment")
            continue
        require(ring < 0 and bias == (ring if mode == "align" else 0), f"{mode}: ring or bias")
        exact, check = (energy(points, panel.target, p) for p in (120, 90))
        require(abs(Q(exact)-Q(check)) <= Q(1, 10**70), "unstable decimal reference")
        error = abs(Q(exact)-Q(ring))
        require(error <= Q(1, 2**36), f"{mode}: independent ring energy mismatch")
        errors[mode] = str(float(error))
    changed = {m: sum(a != b for a, b in zip(coords["align"], coords[m], strict=True))
               for m in ("no", "empty")}
    require(all(changed.values()), "alignment did not change a ring coordinate")
    return dict(different_ring_sites=changed, absolute_error=errors)


def audit(panel, folder, pins):
    inventory = {p.name for p in folder.iterdir()}
    require(inventory in (set(BUILDS), set(BUILDS) | {"summary.json"}), "arm inventory")
    outputs = {}
    records = {}
    for role in BUILDS:
        outputs[role] = {}
        paths = folder/role
        require(paths.is_dir() and not paths.is_symlink() and
                {p.name for p in paths.iterdir()} == set(panel.packets), "mode inventory")
        for mode, expected in panel.packets.items():
            d = paths/mode
            keys = {"request", "stdout", "stderr", "exit"}
            require(not d.is_symlink() and {p.name for p in d.iterdir()} == keys, "file inventory")
            raw = {k: read(d/k) for k in keys}
            require(raw["request"] == expected and raw["exit"] == b"0\n" and not raw["stderr"],
                    f"{role}/{mode}: input, exit or diagnostics")
            outputs[role][mode] = raw["stdout"]
            records[f"{role}/{mode}"] = {k: digest(v) for k, v in raw.items()}
    report = dict(study="RINGDOCK01", plan=PLAN, source=SOURCE, builds=BUILDS, images=pins,
                  records=records, **compare(panel, outputs))
    if "summary.json" in inventory:
        require(read(folder/"summary.json") == encoded(report), "summary mismatch")
    return report


def encoded(report):
    return (json.dumps(report, indent=2, sort_keys=True)+"\n").encode()


def verify(panel, folder, pins, summary_pin):
    """Post hoc relative check on existing records. No execution or changes to the frozen report."""
    report = audit(panel, folder, pins)
    require(digest(read(folder/"summary.json")) == digest(encoded(report)) == summary_pin,
            "unexpected summary digest")
    relative = {}
    for mode in ("align", "no"):
        raw = read(folder/"baseline"/mode/"stdout")
        require(digest(raw) == report["records"]["baseline/"+mode]["stdout"], "changed response")
        points, ring, _ = pose(raw, panel)
        target = Q(energy(points, panel.target, 120))
        require(target < 0, f"{mode}: expected a negative reference")
        error = abs((Q(ring)-target)/target)
        require(error <= Q(1, 2**36), f"{mode}: excessive relative error")
        relative[mode] = float(error)
    return relative


def capture(source, builds, pins, out):
    out.mkdir(mode=0o700)
    panel = prepare(read(source))
    require(pins.keys() == BUILDS.keys() and len(set(pins.values())) == 2, "distinct pins required")
    programs = {role: image(role, builds[role], pins[role]) for role in BUILDS}
    with tempfile.TemporaryDirectory(dir=out) as private:
        for role, program in programs.items():
            binary = Path(private).resolve()/role
            binary.write_bytes(program)
            binary.chmod(0o500)
            for mode, packet in panel.packets.items():
                dest = out/role/mode
                dest.mkdir(parents=True)
                (dest/"request").write_bytes(packet)
                with (dest/"stdout").open("xb") as stdout, (dest/"stderr").open("xb") as stderr:
                    try:
                        p = subprocess.run([binary], input=packet, stdout=stdout, stderr=stderr, timeout=60)
                    except subprocess.TimeoutExpired:
                        status = "timeout"
                    else:
                        status = str(p.returncode)
                (dest/"exit").write_text(status+"\n")
    report = audit(panel, out, pins)
    content = encoded(report)
    with (out/"summary.json").open("xb") as stream:
        stream.write(content)
    return digest(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    for name in BUILDS:
        parser.add_argument(name, type=Path)
        parser.add_argument(name+"_digest")
    parser.add_argument("out", type=Path)
    parser.add_argument("--verify", metavar="SUMMARY_SHA256",
                        help="read existing outputs and apply the supplementary relative check")
    args = parser.parse_args()
    programs = {name: getattr(args, name) for name in BUILDS}
    pins = {name: getattr(args, name+"_digest") for name in BUILDS}
    if args.verify is None:
        print(capture(args.source, programs, pins, args.out))
    else:
        for role in BUILDS:
            image(role, programs[role], pins[role])
        print(json.dumps(verify(prepare(read(args.source)), args.out, pins, args.verify)))
