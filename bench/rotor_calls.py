"""UDR-ROTORCALLS01. Synthetic preparation traces, outside the production build."""

import argparse
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
import os
from pathlib import Path
import shutil
import subprocess

from bench.cartesian_enumeration import internal_pairs
from bench.check_alignment import word
from scripts.dev_dialect import render
from ud2.dms import Atom, Molecule, Torsion
from ud2.protocol import write_batch


ROOT = Path(__file__).resolve().parents[1]
TOPOLOGY = "8b399240d3c72acddef39e3e017359ba5f272d7087a132a105ae85c1a745f5e1"
DRIVER = Path(__file__).with_suffix(".rt")


def instrument(source, dest):
    """Generate only a new diagnostic topology.rs with the same kernel call."""
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != TOPOLOGY:
        raise ValueError("unreviewed topology.rs")
    text = raw.decode()
    for old, new in (
        ("    let mut pairs = Vec::new();", """    for (r, t) in torsions.iter().enumerate() {
        let a = t.atoms;
        eprintln!("rotor {} {} {} {} {}", r, a[0], a[1], a[2], a[3]);
        for &k in &t.mobile { eprintln!("mobile {} {}", r, k); }
        for (i, &v) in rotations[r].iter().enumerate() {
            eprintln!("state {} {} {}", r, i, v);
        }
    }
    for &(i, j) in exclusions { eprintln!("exclude {} {}", i, j); }
    let mut pairs = Vec::new();"""),
        ("        for j in (i+1)..n {", """        for j in (i+1)..n {
            if sites[j].kind != 0 { eprintln!("group {} {} {}", i, j, skipped[j] as u8); }"""),
        ("rotations.iter().any(|state|", "rotations.iter().enumerate().any(|(r, state)|"),
        ("crate::rotor_split(", "observe_rotor(r, "),
        ("                pairs.push((i, j));", """                pairs.push((i, j));
                let pos = pairs.len() - 1;
                eprintln!("push {} {} {}", pos, pairs[pos].0, pairs[pos].1);"""),
        ("    Ok(pairs)", """    eprintln!("end {}", pairs.len());
    Ok(pairs)"""),
    ):
        if text.count(old) != 1:
            raise ValueError(f"ambiguous observation site {old}")
        text = text.replace(old, new)
    text += """
fn observe_rotor(r: usize, a: bool, b: bool, x: bool, y: bool) -> bool {
    let result = crate::rotor_split(a, b, x, y);
    eprintln!("call {} {}{}{}{}{}", r, a as u8, b as u8, x as u8, y as u8, result as u8);
    result
}
"""
    with dest.open("x") as stream:
        stream.write(text)


def build(dest, observed):
    """Use the fixed-pose development modules and adapt only main's exit type."""
    dest = dest.resolve()
    dest.mkdir()
    src = ROOT / "physics/src"
    copy = dest / "physics/src"
    shutil.copytree(src, copy, ignore=shutil.ignore_patterns("topology.rs") if observed else None)
    if observed:
        instrument(src / "topology.rs", copy / "topology.rs")
    (dest / "kernels.rs").write_text(render(ROOT))
    (dest / "bench").mkdir()
    modules, sep, _ = (ROOT / "bench/dev_fixed.rs").read_text().partition("use std::io::")
    entry = DRIVER.read_text().removeprefix("#![dialect(Rust)]")
    if not sep or entry.count("fn main() -> u8") != 1:
        raise ValueError("unexpected development harness")
    driver = dest / "bench/main.rs"
    driver.write_text(modules + "extern crate self as physics;\n"
                      + entry.replace("fn main() -> u8", "fn driver() -> u8")
                      + "\nfn main() -> std::process::ExitCode { driver().into() }\n")
    exe = dest / "probe"
    cmd = ["rustc", "--edition=2024", "-C", "codegen-units=1", "-C", "overflow-checks=yes",
           driver, "-o", exe]
    with (dest / "rustc.log").open("xb") as log:
        subprocess.run(cmd, env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(dest)),
                       stdout=log, stderr=log, check=True, timeout=90)
    return exe


def molecule(n, masked=(), rows=(), exclusions=(), chain=False):
    atoms = [Atom(1 if i in masked else 6, (float(i), (i % 3) * 0.25, -0.0), 0.,
                  0 if i in masked else 2) for i in range(n)]
    bonds = [(i, i+1, 1) for i in range(n-1)] if chain else []
    return Molecule(0, 0, n, "synthetic", atoms=atoms, bonds=bonds,
                    torsions=dict(enumerate(rows)), exclusions=set(exclusions))


def fixtures():
    a = Torsion((2, 0, 1, 3), 0., (0, 4))
    b = Torsion((0, 1, 2, 3), 0., (0,))
    c = Torsion((0, 1, 2, 3), 0., (2, 3, 4, 5, 6))
    d = Torsion((2, 3, 4, 5), 0., (4, 5, 6))
    bad = Torsion((0, 1, 2, 3), 0., (1, 1))
    return {
        "sparse": molecule(5, [1, 2], [a, b, b], [(3, 0)]),
        "unexcluded": molecule(5, [1, 2], [a, b, b]),
        "walk": molecule(7, [2], [c, d], chain=True),
        "override": molecule(7, [2], [c, d], [(3, 0)], chain=True),
        "reverse": molecule(7, [2], [d, c], [(3, 0)], chain=True),
        "no-rotors": molecule(7, [2], chain=True),
        "empty": molecule(5, range(5), [a]),
        "invalid": molecule(5, [1, 2], [a, b, bad]),
    }


def request(mol):
    pocket = {f"{key}_{axis}": v for axis in "xyz" for key, v in (("center", 0.), ("size", 16.))}
    packet = StringIO()
    write_batch(packet, pocket, molecule(1), [mol])
    return packet.getvalue().encode()


def blocked(nb, exclusions, i, j):
    if exclusions:
        return (i, j) in exclusions or (j, i) in exclusions
    frontier = {i}
    for _ in range(3):
        frontier = {k for start in frontier for k in nb[start]}
        if j in frontier:
            return True
    return False


def reference(mol):
    """Independent mobile-set cuts and one-to-three-hop reachability."""
    stats = dict(groups=0, skipped=0, calls=0, saved=0, pairs=0, status=0)
    rows = list(mol.torsions.values())
    if any(len(set(t.mobile)) != len(t.mobile) for t in rows):
        stats["status"] = 2
        return stats, b"", b"invalid mobile atom\n"

    nb = [[] for _ in mol.atoms]
    for i, j, _ in mol.bonds:
        nb[i].append(j)
        nb[j].append(i)
    out, trace = StringIO(), StringIO()
    print("ligand", mol.size, len(rows), file=out)
    for i, atom in enumerate(mol.atoms):
        print("site", i, atom.kind, *map(word, atom.xyz), *nb[i], file=out)
    cuts = []
    for r, row in enumerate(rows):
        print("rotor", r, *row.atoms, file=trace)
        for k in row.mobile:
            print("mobile", r, k, file=trace)
        free = set(range(mol.size)).difference(row.atoms[1:3])
        moving = free.intersection(row.mobile)
        cuts.append((free, moving))
        for k in range(mol.size):
            print("state", r, k, int(k in moving) if k in free else -1, file=trace)
    for i, j in sorted(mol.exclusions):
        print("exclude", i, j, file=trace)

    actual = []
    live = [i for i, atom in enumerate(mol.atoms) if atom.kind != 0]
    for i, j in combinations(live, 2):
        skip = blocked(nb, mol.exclusions, i, j)
        print("group", i, j, int(skip), file=trace)
        stats["groups"] += 1
        if skip:
            stats["skipped"] += 1
            continue
        for r, (free, moving) in enumerate(cuts):
            split = {i, j} <= free and len({i, j} & moving) == 1
            flags = (i in free, j in free, i in moving, j in moving, split)
            print("call", r, "".join(str(int(x)) for x in flags), file=trace)
            stats["calls"] += 1
            if split:
                print("push", len(actual), i, j, file=trace)
                actual.append((i, j))
                stats["saved"] += len(rows) - r - 1
                break
    # Separate full-set construction, independent of short-circuit control flow.
    pairs = internal_pairs(mol)
    if tuple(actual) != pairs:
        raise ValueError("set and trace references disagree")
    for i, j in pairs:
        print("pair", i, j, file=out)
    stats["pairs"] = len(pairs)
    print("end", len(pairs), file=trace)
    return stats, out.getvalue().encode(), trace.getvalue().encode()


def check_case(folder, mol):
    stats, out, trace = reference(mol)
    expected = {"request": request(mol), "plain.out": out, "observed.out": out,
                "observed.err": trace, "plain.err": trace if stats["status"] else b""}
    for arm in ("plain", "observed"):
        expected[f"{arm}.exit"] = f"{stats['status']}\n".encode()
    for name, data in expected.items():
        path = folder / name
        if path.read_bytes() != data:
            raise ValueError(f"{folder.name}/{name} differs from reference")
    return stats


def replay(folder):
    return {name: check_case(folder / name, mol) for name, mol in fixtures().items()}


def capture(folder, plain=None, observed=None):
    if (plain is None) != (observed is None):
        raise ValueError("supply both binaries or neither")
    folder.mkdir()
    mode = "supplied" if plain else "development"
    if plain is None:
        plain = build(folder / "clean-build", False)
        observed = build(folder / "trace-build", True)
    arms = {"plain": plain.resolve(strict=True), "observed": observed.resolve(strict=True)}
    binaries = {name: sha256(path.read_bytes()).hexdigest() for name, path in arms.items()}
    if binaries["plain"] == binaries["observed"]:
        raise ValueError("identical binaries cannot establish a two-arm comparison")
    meta = dict(mode=mode, binaries=binaries, driver=sha256(DRIVER.read_bytes()).hexdigest(),
                script=sha256(Path(__file__).read_bytes()).hexdigest(), topology=TOPOLOGY)
    (folder / "sources.json").write_text(json.dumps(meta, indent=2) + "\n")
    for name, mol in fixtures().items():
        case = folder / name
        case.mkdir()
        data = request(mol)
        (case / "request").write_bytes(data)
        for arm, exe in arms.items():
            with (case / f"{arm}.out").open("xb") as out, (case / f"{arm}.err").open("xb") as err:
                proc = subprocess.run([exe], input=data, stdout=out, stderr=err, timeout=10)
            (case / f"{arm}.exit").write_text(f"{proc.returncode}\n")
    return replay(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    generate = commands.add_parser("instrument")
    generate.add_argument("source", type=Path)
    generate.add_argument("dest", type=Path)
    run = commands.add_parser("capture")
    run.add_argument("folder", type=Path)
    run.add_argument("--plain", type=Path)
    run.add_argument("--observed", type=Path)
    commands.add_parser("replay").add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.action == "instrument":
        instrument(args.source, args.dest)
        return
    results = (capture(args.folder, args.plain, args.observed) if args.action == "capture"
               else replay(args.folder))
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
