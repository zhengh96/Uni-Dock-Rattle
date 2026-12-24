"""DEFER02. Run five private Rattle verdicts on the frozen projection packets."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess

from bench import defer_projection as overlay


ARCHIVE = "31242398d6d6d95c8849455b97bb16b09eee143a2769a58dc6a58c8ce5d50275"
REDUCED = "6f2fcd0198f1d2f3f5df32d86072e8e4dde7271846b62c5bf16ccfcbae7ad3e9"
ARMS = ("plain", "control", "defer", "poison", "candidate")
CRATES = ("physics", "dock", "kernel", "gaussian")
BIN = Path("bazel-out/k8-fastbuild/bin")
PHASES = tuple(f"{crate}-{p}" for crate in ("physics", "dock")
               for p in ("interface", "bodies", "contracts", "theorem",
                         "typing" if crate == "physics" else "verdict"))
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
ACTIONS = "7bf74568362ea10a9705007196450fd0397d3f359191366a2c11133900e318de"
PACKETS = "39d6489dc714d61eb9e03f0cec9948a6ee69f719a1048b61b9eb2a34f4f0c95e"
SOURCES = {
    "plain": "6b62a355d43e4f494432865316bd8701a8d994a6a75a6702493831aed4f40568",
    "control": "1b0477647166dd787f3d31ee9f09c0c9c95ba719d5e271f0efbaac2935762892",
    "defer": "d26766fa6a2828cefaf9cb438067f7ed405860ccf6eeb93a0706288b175006c6",
    "poison": "5ca0110dff82df826745380a2b8dfabaa1fd64fe2d28dbe912c7e948e01a71ff",
    "candidate": "8a6509705525b3d505d49e0321ea71cbd2e481d8b87f4c1cf599910d1c9c9205",
}


def _digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sources(project):
    return {str(f.relative_to(project)): sha256(f.read_bytes()).hexdigest()
            for crate in CRATES for f in (project / crate).rglob("*") if f.is_file()}


def check_sources(root, arm):
    actual = sources(root / "project")
    saved = json.loads((root / "observed/sources.json").read_bytes())
    if saved != actual or _digest(actual) != SOURCES[arm]:
        raise ValueError(f"wrong source tree for {arm}")


def receipt(root, arm):
    """Check the ten recorded Rattle phases against the source and verdict to run."""
    check_sources(root, arm)
    project, records = root / "project", root / "observed"
    compiler = project / BIN / "external/rattle+/rattle"
    if (sha256(compiler.read_bytes()).hexdigest() != COMPILER
            or (records / "compiler.sha256").read_text().strip() != COMPILER
            or (root / "exit").read_text().strip() != "0"):
        raise ValueError(f"wrong compiler or failed build for {arm}")
    commands = [json.loads((records / (p + ".argv")).read_bytes()) for p in PHASES]
    if _digest(commands) != ACTIONS:
        raise ValueError(f"wrong native actions for {arm}")
    outputs = {}
    for key, args in zip(PHASES, commands, strict=True):
        product = project / args[args.index("--output") + 1]
        digest = sha256(product.read_bytes()).hexdigest()
        if not product.stat().st_size or digest != (records / (key + ".sha256")).read_text().strip():
            raise ValueError(f"changed {key} for {arm}")
        outputs[key] = digest
    return outputs


@dataclass(frozen=True)
class Case:
    name: str
    packet: bytes
    solves: int
    refinements: int
    atoms: int
    heavy: int


def synthetic():
    shapes = {"free": (7, 5), "fixed": (7, 5), "rigid": (1, 1), "coupled": (5, 5)}
    packets = list(overlay.synthetic_packets())
    if _digest([(k, sha256(b).hexdigest(), n) for k, b, n in packets]) != PACKETS:
        raise ValueError("wrong synthetic packet set")
    for name, packet, count in packets:
        yield Case(name, packet, count, 2, *shapes[name.split("-")[0]])


def disclosed(raw):
    if sha256(raw).hexdigest() != ARCHIVE:
        raise ValueError("wrong exposed packet digest")
    packet = raw.replace(b"DOCK3 1 1234567 64 ", b"DOCK3 1 1234567 1 ", 1)
    if sha256(packet).hexdigest() != REDUCED:
        raise ValueError("wrong single-chain digest")
    return Case("1G9V-single", packet, 20, 1, 47, 25)


def _reply(case, reply):
    """Each case retains every refined pose, without FF or atom decomposition."""
    lines = iter(reply.splitlines())
    if next(lines, b"") != f"poses 0 {case.refinements}".encode():
        raise ValueError("wrong pose count")
    for _ in range(case.refinements):
        for width in [21] + [3] * case.atoms + [5] * case.heavy:
            values = next(lines, b"").split()
            if len(values) != width or not all(math.isfinite(float(x)) for x in values):
                raise ValueError("missing or invalid reply row")
            if width == 21 and float(values[18]) != case.heavy:
                raise ValueError("wrong number of heavy sites")
        if next(lines, b"") != b"none":
            raise ValueError("expected a plain result")
    if next(lines, None) is not None:
        raise ValueError("extra output")


def _dimensions(case, tape):
    # Verify common shapes too. Pairwise equality alone cannot detect a
    # truncated vector in all three copies of the same tracing overlay.
    fixed = case.packet.split(b"\n", 1)[0].split()[8] == b"1"
    for event in tape.splitlines():
        tag = event.split(b" ", 1)[0]
        if tag == b"B":
            _, n, mode, _ = event.split()
            if mode != (b"true" if fixed else b"false"):
                raise ValueError("wrong chart")
            torsions = int(n)
            width = torsions + (0 if fixed else 6)
        elif tag in (b"C", b"S", b"I", b"T", b"N"):
            sizes = [width]
            if tag in (b"C", b"S"):
                sizes = [3 * case.atoms, 3, torsions, 3 * case.atoms if tag == b"C" else width]
            lists = re.findall(rb"\[([^\]]*)\]", event)
            vectors = [v.split(b", ") if v else [] for v in lists]
            if list(map(len, vectors)) != sizes:
                raise ValueError("wrong coordinate or gradient dimension")
            for vec in vectors:
                for word in vec:
                    overlay._number(word)
            if tag == b"C":
                overlay._number(event.split(b" ", 2)[1])


def check(case, runs):
    if set(runs) != set(ARMS):
        raise ValueError("incomplete native panel")
    reply = runs["plain"][0]
    _reply(case, reply)
    for arm in ARMS:
        out, log = runs[arm]
        if out != reply or (log and arm not in overlay.ARMS):
            raise ValueError("reply mismatch or unexpected diagnostics")
    traced = {arm: runs[arm] for arm in overlay.ARMS}
    stats = overlay.compare(traced, case.solves, case.refinements)
    _dimensions(case, runs["control"][1])
    return stats


def run(case, tools, dest):
    dest.mkdir()
    (dest / "request").write_bytes(case.packet)
    runs = {}
    for arm, tool in tools.items():
        out = dest / (arm + ".response")
        err = dest / (arm + ".trace")
        with out.open("xb") as stdout, err.open("xb") as stderr:
            p = subprocess.run([tool], input=case.packet, stdout=stdout, stderr=stderr, timeout=60)
        (dest / (arm + ".exit")).write_text(str(p.returncode) + "\n")
        p.check_returncode()
        runs[arm] = out.read_bytes(), err.read_bytes()
    stats = check(case, runs)
    digests = {f.name: sha256(f.read_bytes()).hexdigest() for f in sorted(dest.iterdir())}
    return {"work": stats, "files": digests}


def panel(builds, archive, dest):
    dest.mkdir(mode=0o700)
    tools = {k: (builds / k / "project" / BIN / "dock/dock.verdict").resolve()
             for k in ARMS}
    receipts = {arm: receipt(builds / arm, arm) for arm in ARMS}
    binaries = {arm: outputs["dock-verdict"] for arm, outputs in receipts.items()}
    if len(set(binaries.values())) != len(ARMS):
        raise ValueError("reused verdict")
    (dest / "binaries.json").write_text(json.dumps(binaries, sort_keys=True) + "\n")
    cases = list(synthetic())
    if archive is not None:
        cases.append(disclosed(archive.read_bytes()))
    data = {}
    for case in cases:
        record = run(case, tools, dest / case.name)
        data[case.name] = record
        print(case.name, record["work"], flush=True)
    small = [c.name for c in cases if c.refinements == 2]
    if len(small) != 8 or not any(data[k]["work"]["deferred"] for k in small):
        raise ValueError("missing direct omission")
    for k in ("coupled-0", "coupled-1"):
        if data[k]["work"]["deferred"] or not data[k]["work"]["fallback"]:
            raise ValueError("missing coupled fallback")
    for arm in ARMS:
        if receipt(builds / arm, arm) != receipts[arm]:
            raise ValueError(f"build changed during replay for {arm}")
    (dest / "report.json").write_text(json.dumps(
        {"scope": "synthetic-only" if archive is None else "DEFER02",
         "sources": SOURCES, "compiler": COMPILER, "actions": ACTIONS,
         "outputs": receipts, "records": data}, sort_keys=True, indent=2) + "\n")


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path)
    parser.add_argument("dest", type=Path)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--archive", type=Path, help="approved original 1G9V request")
    scope.add_argument("--synthetic-only", action="store_true", help="public subset only")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = arguments()
    panel(args.builds, args.archive, args.dest)
