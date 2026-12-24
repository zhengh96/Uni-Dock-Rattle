"""UDR-FARTRIAL01. Measure two private full Cartesian variants, with separate audits."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess

from bench.far_flags import REQUESTS, ROOT, instrument
from scripts.dev_dialect import render


PINS = {
    "bench/far_flags.py": "a96fab74b596aad27e3e6377bb9e964554e012667e85ccbaed70dc4213a1b6f1",
    "bench/far_flags.rs": "7b2e00af0691873961ecf5000bfe87f64bd3e64b719f1d1fb61317544e7d8623",
    "scripts/dev_dialect.py": "670778909fc00c69c0978d6a44045a260a1ac9fabe84babccb3e6ab0b28e226e",
}
MODULES = ("geometry", "grid", "input", "topology", "torsion", "vina", "cutoff", "score")
TIMED_SOURCES = "6248f4d93898bb5e0ee7882300cf85c0af1729be863735bb245f5c7cd5e51783"
COUNTS = {"1G9V": (1199, 986, 152, 0, 0), "1S19": (2022, 1413, 381, 7, 3),
          "2BSM": (2115, 1506, 153, 11, 2)}


def projected(source):
    """Keep the original as reference. Both duplicate variants discard the same fields."""
    original = source.decode()
    copy = instrument(source)[len(original):]
    for old, new in [
        ("pub(crate) fn trial<F, R>", "pub(crate) fn far<const SCREEN: bool, const LOG: bool, F, R>"),
        ("audit.flags(a, b, gap, w.hydrophobic)", """if SCREEN && crate::omit(gap, w.hydrophobic) {
                    (false, false, false)
                } else {
                    let flags = a.contact_flags(b);
                    if LOG {
                        audit.calls += 1;
                        audit.hydro += usize::from(flags.0);
                    }
                    flags
                }"""),
        ("audit.angles += 1;", "if LOG { audit.angles += 1; }"),
        ("sx, sy, sz) = crate::cartesian_step(",
         "(_, _, gx), (_, _, gy), (_, _, gz)) = crate::cartesian_step("),
        ("audit.steps.push([e, angular, sx.2, sy.2, sz.2].map(crate::bits));",
         "if LOG { audit.steps.push([e, angular, gx, gy, gz].map(crate::bits)); }"),
        ("local = [sx.2, sy.2, sz.2];", "local = [gx, gy, gz];"),
        ("audit.attachments.push((k, g[k].map(crate::bits)));",
         "if LOG { audit.attachments.push((k, g[k].map(crate::bits))); }"),
    ]:
        if copy.count(old) != 1:
            raise ValueError("ambiguous diagnostic edit")
        copy = copy.replace(old, new)
    return original + copy


def build(folder):
    for name, pin in PINS.items():
        if sha256((ROOT / name).read_bytes()).hexdigest() != pin:
            raise ValueError(f"unexpected source {name}, use the frozen export")
    folder.mkdir()
    src = ROOT / "physics/src"
    for mod in MODULES:
        shutil.copyfile(src/f"{mod}.rs", folder/f"{mod}.rs")
    (folder/"objective.rs").write_text(projected((src/"objective.rs").read_bytes()))
    (folder/"kernels.rs").write_text(render(ROOT))
    # Reuse the previous experiment's guard and scalar fault controls verbatim.
    old = (ROOT/"bench/far_flags.rs").read_text().split("\n", 1)[1]
    front = old[:old.index("impl Audit")] + old[old.index("fn controls"):old.index("fn main")]
    (folder/"front.rs").write_text(front.replace("    screened: bool,\n", ""))
    shutil.copyfile(Path(__file__).with_suffix(".rs"), folder/"main.rs")
    cmd = ["rustc", "--edition=2024", "-C", "codegen-units=1", "-C", "overflow-checks=yes",
           "-C", "opt-level=3", "main.rs", "-o", "probe"]
    (folder/"command.json").write_text(json.dumps(cmd))
    subprocess.run(cmd, check=True, cwd=folder, timeout=90)
    return folder/"probe"


def packet(root, name):
    raw = (root/name/"plain/request").read_bytes()
    if sha256(raw).hexdigest() != REQUESTS[name]:
        raise ValueError(f"unexpected request {name}")
    return raw.split(b"\n", 1)[1].split(b"\nFF1 ", 1)[0]


def invoke(program, cmd, data):
    return subprocess.run([program, cmd], input=data, check=True,
                          stdout=subprocess.PIPE, timeout=20).stdout


def audit(program, data, charged=False):
    lines = invoke(program, "charged" if charged else "audit", data).splitlines()
    return dict(zip("AB", map(json.loads, lines), strict=True))


def validate(result):
    a, b = result["A"], result["B"]
    for key in ("energy", "gradient", "pairs", "routes", "steps", "writes", "angles"):
        if a[key] != b[key]:
            raise ValueError(f"different {key}")
    hits = sum(row[0] == 0 for row in a["pairs"])
    if (not a["routes"] or not a["gradient"] or hits <= 0 or len(a["steps"]) != hits
            or any(len(row) != 5 for row in a["steps"]) or a["calls"] != hits
            or not 0 <= b["hydro"] <= b["calls"] <= hits or not b["hydro"] <= a["hydro"] <= hits):
        raise ValueError("incorrect work count")
    return dict(hits=hits, skipped=hits-b["calls"], hydro_saved=a["hydro"]-b["hydro"],
                angles=a["angles"], attachments=len(a["writes"]), internal=len(a["pairs"])-hits,
                gradient_words=3*len(a["gradient"]))


def schedule():
    names = list(REQUESTS)
    for i in range(12):
        k = i % len(names)
        for name in names[k:] + names[:k]:
            yield i, name, ("AB", "BA")[i % 2]


def summary(records):
    if [(r["block"], r["name"], r["order"]) for r in records] != list(schedule()):
        raise ValueError("wrong schedule")
    for r in records:
        if r["calls"] != 1024 or any(len(r[a]) != 2 or any(type(t) != int or t <= 0
                                                            for t in r[a]) for a in "AB"):
            raise ValueError("invalid timing record")

    def stats(groups):
        def ratio(group, k):
            return sum(r["B"][k] for r in group) / sum(r["A"][k] for r in group)
        out = {}
        for k, name in enumerate(("cpu", "wall")):
            values = [ratio(group, k) for group in groups]
            out[name] = dict(median=median(values), low=min(values), high=max(values),
                             improved=sum(v < 1 for v in values))
        return out

    systems = {s: stats([[r] for r in records if r["name"] == s]) for s in REQUESTS}
    blocks = [[r for r in records if r["block"] == i] for i in range(12)]
    pooled = stats(blocks)
    advance = (pooled["cpu"]["median"] <= .97 and pooled["cpu"]["improved"] >= 9
               and all(r["cpu"]["median"] <= 1.01 for r in systems.values()))
    return dict(systems=systems, pooled=pooled, AB=stats(blocks[::2]), BA=stats(blocks[1::2]),
                advance=advance)


def snapshot(cpu):
    siblings = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
    return dict(load=os.getloadavg(), siblings=siblings.read_text().strip(),
                ticks=[line for line in Path("/proc/stat").read_text().splitlines()
                       if line.startswith("cpu")])


def run(src, out):
    if platform.machine() != "x86_64" or platform.system() != "Linux" or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("pin one Linux x86-64 CPU")
    cpu, = os.sched_getaffinity(0)
    out.mkdir(mode=0o700)
    # Only the archived panel needs the historical numerical tree. Synthetic
    # controls continue to exercise the current translation on later branches.
    paths = [ROOT/f"physics/src/{m}.rs" for m in (*MODULES, "objective")]
    paths.extend(ROOT/c/"src/lib.rt" for c in ("kernel", "gaussian", "physics"))
    if sha256(b"".join(p.read_bytes() for p in paths)).hexdigest() != TIMED_SOURCES:
        raise ValueError("use the frozen timing sources")
    packets = {s: packet(src, s) for s in REQUESTS}
    program = build(out/"build")
    invoke(program, "controls", b"")
    work, reference = {}, {}
    for s, data in packets.items():
        result = audit(program, data)
        (out/f"{s}.json").write_text(json.dumps(result))
        work[s] = row = validate(result)
        if tuple(row[k] for k in ("hits", "skipped", "hydro_saved", "angles", "attachments")) != COUNTS[s]:
            raise ValueError("work differs from FARFLAGS01")
        reference[s] = result["A"]
    (out/"work.json").write_text(json.dumps(work))
    records = []
    with (out/"times.jsonl").open("x") as log:
        for i, s, order in schedule():
            before = snapshot(cpu)
            raw = invoke(program, order, packets[s])
            after = snapshot(cpu)
            (out/f"{i:02}-{s}.json").write_bytes(raw)
            r = json.loads(raw)
            for k in ("energy", "gradient"):
                if r.pop(k) != reference[s][k]:
                    raise ValueError("timed output changed")
            r.update(block=i, name=s, order=order, before=before, after=after)
            print(json.dumps(r), file=log, flush=True)
            records.append(r)
    return summary(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.captures, args.output.resolve()), indent=2))
