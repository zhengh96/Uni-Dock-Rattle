"""Closed AnTT witnesses for the fixed ROTORCALLS01 development protocol."""

import argparse
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
REQUESTS = {
    "empty": "9be58995ee521d178e1bc3929d9ff559a3b037163c34103895ba8afdabe176fd",
    "invalid": "20f2d25a8cfe2b6da5b3c4459fc79886a7cad6a8afa11f79772b56ee6bc83792",
    "no-rotors": "309fd3698755d37aecadb736fd9108fe89f649ac499fd6715ae2e6554c5aab20",
    "override": "bb91d231d0a258429570bd1737dd94860eb4b27c1de11189aaf44e79561abf0a",
    "reverse": "88e376db1c4524f385ced0a977c981c2efc73ccad79bfbe9d0bff7e28b210394",
    "sparse": "d91585a11d8c82b3f19a13a1cccda3300a126b3783bc304e01494c5014f5c50b",
    "unexcluded": "55742cc5acf8749a62ed94c67392977a338342734f0dd285c501e9c78e424d58",
    "walk": "8de7e5ff110893a714bf55a6d6ace16313fb1e7a3f06bc3691022d50ee14925f",
}
FILES = ("request", "plain.out", "plain.err", "plain.exit",
         "observed.out", "observed.err", "observed.exit")
IMPORTS = """use DockRoundoff.CartesianIndices as I
use DockRoundoff.CartesianReceived as C
use DockRoundoff.CartesianRoster as U
use DockRoundoff.IntraExclude as E
use DockRoundoff.IntraPrepared as P
use DockRoundoff.IntraRotor as V
use DockRoundoff.RotorRefine as R
from RattleFloats.Ieee use binary64, of_bits
from native.Bool use eqb
from std.Bool use cond, false, true
from std.List use List, [], ◌∷◌
from std.Option use none, some
from std.Path use ap, refl, subst, sym, ◌∙◌, ◌≡◌
"""


def require(ok, field):
    if not ok:
        raise ValueError(f"unexpected {field}")


def snapshot(folder):
    data = {name: {f: (folder / name / f).read_bytes() for f in FILES} for name in REQUESTS}
    manifest = {f"{n}/{f}": sha256(b).hexdigest() for n, row in data.items() for f, b in row.items()}
    return sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest(), data


def seq(values):
    items = ", ".join(values)
    return f"[ {items} ]" if items else "[]"


def tup(values):
    return "(" + ",".join(map(str, values)) + ")"


def pack(proofs, end="refl"):
    for step in reversed(proofs):
        end = f"({step}, {end})"
    return end


def inputs(name, packet):
    # These eight hashes fix one receptor atom and one ligand, without
    # ranges or penalties. The reader deliberately has no general RD3 mode.
    require(sha256(packet).hexdigest() == REQUESTS[name], "RD3 packet")
    lines = iter(packet.decode("ascii").splitlines()[4:])
    n, bonds, count, exclusions, _ = map(int, next(lines).split())
    sites, nb, raw, prefix = [], [[] for _ in range(n)], [], []
    stdout = [f"ligand {n} {count}"]
    for i in range(n):
        atom = next(lines).split()
        bits = [struct.unpack(">Q", struct.pack(">d", float(x)))[0] for x in atom[:3]]
        xyz = tup(f"(of_bits binary64 {b})" for b in bits)
        sites.append(f"({int(atom[5])},{xyz})")
        stdout.append(f"site {i} {atom[5]} " + " ".join(map(str, bits)))
    for _ in range(bonds):
        a, b = map(int, next(lines).split())
        nb[a].append(b)
        nb[b].append(a)
    neighbors = "[]"
    for i in reversed(range(n)):
        stdout[i+1] += "".join(f" {j}" for j in nb[i])
        if nb[i]:
            neighbors = f"cond (eqb i {i}) {seq(map(str, nb[i]))} ({neighbors})"
    for r in range(count):
        row = next(lines).split()
        atoms = list(map(int, row[:4]))
        mobile = list(map(int, row[6:6 + int(row[5])]))
        raw.append(f"({tup(atoms)}, {seq(map(str, mobile))})")
        prefix.append(f"rotor {r} " + " ".join(map(str, atoms)))
        prefix.extend(f"mobile {r} {k}" for k in mobile)
        for i in range(n):
            value = -1 if i in atoms[1:3] else int(i in mobile)
            prefix.append(f"state {r} {i} {value}")
    xs = []
    for _ in range(exclusions):
        pair = next(lines)
        prefix.append("exclude " + pair)
        xs.append(tup(map(int, pair.split())))
    require(list(lines) == ["0 0", "0"], "RD3 suffix")
    return seq(sites), neighbors, seq(xs), raw, prefix, stdout


@dataclass
class Group:
    i: int
    j: int
    skipped: str
    calls: list[str] = field(default_factory=list)
    pushed: list[str] = field(default_factory=list)


def records(data):
    require(data.endswith(b"\n") and b"\r" not in data, "record terminator")
    return data[:-1].decode("ascii").split("\n")


def read_groups(lines):
    groups = []
    pushes = 0
    require(lines, "empty trace")
    for line in lines[:-1]:
        if m := re.fullmatch(r"group (\d+) (\d+) ([01])", line):
            groups.append(Group(int(m[1]), int(m[2]), m[3]))
        elif m := re.fullmatch(r"call (\d+) ([01]{5})", line):
            require(groups and not groups[-1].pushed and m[1] == str(len(groups[-1].calls)), "call")
            groups[-1].calls.append(tup("true" if b == "1" else "false" for b in m[2]))
        elif m := re.fullmatch(r"push (\d+) (\d+) (\d+)", line):
            require(groups and not groups[-1].pushed and m[1] == str(pushes), "append")
            groups[-1].pushed.append(tup((int(m[2]), int(m[3]))))
            pushes += 1
        else:
            raise ValueError("malformed grouped trace")
    require(lines[-1] == f"end {pushes}", "end of trace")
    return groups


def render(name, data):
    sites, neighbors, xs, raw, prefix, stdout = inputs(name, data["request"])
    bad = name == "invalid"
    status = b"2\n" if bad else b"0\n"
    require(data["plain.exit"] == data["observed.exit"] == status, "exit status")
    require(data["plain.out"] == data["observed.out"], "changed host output")
    require(data["plain.err"] == (b"invalid mobile atom\n" if bad else b""), "host diagnostics")
    p = name.replace("-", "_")
    declarations = []

    def emit(label, kind, term, proof=False):
        symbol = f"{p}_{label}"
        qualifier = "pub" if proof else "abbrev"
        space = "" if term.startswith("\n") else " "
        declarations.append(f"{qualifier} {symbol} : {kind}\n{symbol} ={space}{term}\n")
        return symbol

    sites = emit("sites", "List U.Input", sites)
    declarations.append(f"abbrev {p}_nb : E.Nb\n{p}_nb i = {neighbors}\n")
    exclusions = emit("exclusions", "List I.Key", xs)
    rotors = emit("raw", "List V.Raw", seq(raw))
    args = f"{p}_nb {exclusions} {rotors}"
    if bad:
        require(data["observed.err"] == data["plain.err"] and not data["plain.out"], "abort record")
        emit("abort", f"P.build {sites} {args} ≡ none", "refl", True)
        return "\n".join(declarations)

    trace, out = records(data["observed.err"]), records(data["observed.out"])
    require(trace[:len(prefix)] == prefix, "host torsions, state or exclusions")
    require(out[:len(stdout)] == stdout, "site words or neighbors")
    returned = []
    for line in out[len(stdout):]:
        m = re.fullmatch(r"pair (\d+) (\d+)", line)
        require(m, "final key")
        returned.append(tup((int(m[1]), int(m[2]))))
    groups = read_groups(trace[len(prefix):])
    names, pushed, keys, runs = [], [], [], []
    for index, g in enumerate(groups):
        key = tup((g.i, g.j))
        keys.append(key)
        calls = emit(f"calls_{index}", "List R.Entry", seq(g.calls))
        names.append(calls)
        pushed.extend(g.pushed)
        flag = "true" if g.skipped == "1" else "false"
        emit(f"group_{index}",
             f"(E.skipped {p}_nb {exclusions} {g.i} {g.j} ≡ {flag}) × "
             f"(R.replay [ {key} ] [ {calls} ] ≡ {seq(g.pushed)})", "(refl, refl)", True)
        # A skip or an empty rotor list demands a direct equality to [].
        # The full literal list above still includes any illicit extra call.
        runs.append("refl" if g.skipped == "1" or not raw else pack(["(refl,refl)"] * len(g.calls)))
    ids = emit("keys", "List I.Key", seq(keys))
    logs = emit("logs", "List (List R.Entry)", seq(names))
    actual = emit("appends", "List I.Key", seq(pushed))
    final = emit("returned", "List I.Key", seq(returned))
    emit("enumerated", f"{ids} ≡ R.candidates {sites}", "refl", True)
    emit("run", f"R.Run {args} {ids} {logs}", pack(runs), True)
    emit("pushes", f"C.Pushes {ids} {logs} {actual}", pack(["refl"] * len(pushed), "(refl,refl)"), True)
    emit("readback", f"{actual} ≡ {final}", "refl", True)
    emit("prepared", f"P.build {sites} {args} ≡ some {final}",
         f"\n    let legal = (V.prepare (U.count {sites}) {rotors}).0 refl in\n"
         f"    let seen = subst (λ ks. R.Run {args} ks {logs}) {p}_enumerated {p}_run in\n"
         f"    R.prepared {sites} {args} {logs} legal seen ∙\n"
         f"    ap some (ap (λ ks. R.replay ks {logs}) (sym {p}_enumerated) ∙\n"
         f"        C.emitted {ids} {logs} {actual} {p}_pushes ∙ {p}_readback)", True)
    return "\n".join(declarations)


def write_project(folder, pin, dest):
    digest, data = snapshot(folder)
    require(digest == pin, "receipt digest")
    require(dest.resolve().parent == ROOT, "project location, place it beside roundoff")
    source = IMPORTS + "\n" + "\n".join(render(k, row) for k, row in data.items())
    project = json.loads((ROOT / "roundoff/antt-project.json").read_bytes())
    project["name"] = "RotorWitnesses"
    project["mounts"]["DockRoundoff"] = "../roundoff"
    dest.mkdir(mode=0o700)
    (dest / "src").mkdir()
    (dest / "antt-project.json").write_text(json.dumps(project, indent=2) + "\n")
    (dest / "src/Lib.antt").write_text(source)
    return sha256(source.encode()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="command")
    sub.add_parser("digest").add_argument("folder", type=Path)
    emit = sub.add_parser("emit")
    emit.add_argument("folder", type=Path)
    emit.add_argument("pin")
    emit.add_argument("destination", type=Path)
    a = parser.parse_args()
    print(snapshot(a.folder)[0] if a.command == "digest"
          else write_project(a.folder, a.pin, a.destination))
