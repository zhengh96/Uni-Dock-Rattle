"""UDR-CROP01. Fixed-pose TYK2 boundary controls. All outputs stay private."""

import argparse
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import struct
import subprocess

from rdkit import Chem
import yaml

from ud2 import forcefield
from ud2.config import resolve
from ud2.dms import load
from ud2.output import SCALARS, TERMS, numbers, records, residue_layout
from ud2.protocol import write_batch


TARGET = 387
CENTERS = {"edge": -13.587, "inside": -13.58701, "outside": -13.58699}
TOL = 1e-10
ZERO = (0.,) * len(TERMS)
NATIVE = "bf8deccf7f7953fb1094a4e0290cb80c0140ccf0a85e078506871ba06c91f19f"
ORIGINAL = "3df4b6115c30e32d81e22fbe359d52af5cffb65965d6b8034474cc3cd597ed56"
LAUNCHER = "2a1fc7a9eddf5d64e875dd922fa11a737fc4a192d96fe750aa2d5c85f2677152"
LIGAND = "0e26f107538fa58980f4e34e4c5c5f548d8765d51c57536c5e928712d9e9f153"
RECEPTOR = "c5833e9c3c19c22505c36c933b500a388a1872a00731fa9f176da734a6a0c7ee"
# Archived request bytes, original SDF and candidate SDF, respectively.
ARCHIVE = {
    "edge": ("4757f62c8ceb9db49dde73e08034067194f66abffb24a087fe7912904ab0ff0e",
             "c661ccbf76656a31adc769153ccef0898f27d08ab5a195cf010788d1f2a7b240",
             "3cfd63d60ddfc49224c9b5ffa5bfda63a09df8aaa08d00b8f4a509e58fffaed0"),
    "inside": ("724db673caa076811d98a6fd269cb39704fd95bda4394fd6d0fde9b129ee23b1",
               "9241c8a7acde7bf18bc18ad666d20765950655b359ae64864c988d1e39ebbbfe",
               "7b0af352b124a6b930ee13bd8a3a4352675658294b88845f96b9957547f56073"),
    "outside": ("f178e94ab643124b9701c2ef05d3990546b62d83bdf6121d3ae4ae04e5d59089",
                "c3aab9a54260837a18b2dd6b5913b498939e12ea065a1a700152b3c076b35fbe",
                "fb45487db4615317ca08a948ef89235f72e5842f55442c229c130848881091ce"),
}


def single(x):
    return struct.unpack("!f", struct.pack("!f", x))[0]


def roster(atoms, center_z, bits):
    """Original DMS indices. Round each operation including the endpoint."""
    rounded = {32: single, 64: float}[bits]
    bounds = []
    for center in (-4.5569, 25.1376, center_z):
        half = rounded(rounded(30) / 2)
        lo = rounded(rounded(rounded(center) - half) - 8)
        hi = rounded(rounded(rounded(center) + half) + 8)
        bounds.append((lo, hi))
    return [i for i, a in enumerate(atoms) if a.kind and
            all(lo <= rounded(x) <= hi for (lo, hi), x in zip(bounds, a.xyz, strict=True))]


def verify_rosters(atoms):
    lists = {f"{key}{bits}": roster(atoms, z, bits)
             for key, z in CENTERS.items() for bits in (32, 64)}
    common = [i for i in lists["edge64"] if i != TARGET]
    for key, ids in lists.items():
        include = key in {"inside32", "inside64", "edge64"}
        if (TARGET in ids) != include or [i for i in ids if i != TARGET] != common:
            raise ValueError(f"unexpected crop roster in {key}")
    return lists


def variant(atoms, sign):
    changed = atoms.copy()
    x, y, z = atoms[TARGET].xyz
    adjacent = math.nextafter(z, {-1: -math.inf, 1: math.inf}[sign])
    if single(z) != single(adjacent):
        raise ValueError("intervention changed the binary32 input")
    changed[TARGET] = replace(atoms[TARGET], xyz=(x, y, adjacent))
    return changed


# Radii in hundredths of an angstrom, indexed by the explicit Vina type.
RADII = (110, 192, 190, 190, 180, 180, 180, 180, 170, 170, 170,
         170, 150, 220, 210, 200, 180, 200, 220, 230, 120)


def gaussians(site, ligand):
    ids = []
    with localcontext() as ctx:
        ctx.prec = 75
        g1 = g2 = Decimal(0)
        for i, a in enumerate(ligand):
            if not a.kind:
                continue
            q = sum((Fraction(x) - Fraction(y))**2
                    for x, y in zip(a.xyz, site.xyz, strict=True))
            if q >= 64:
                continue
            ids.append(i)
            distance = (Decimal(q.numerator) / q.denominator).sqrt()
            d = distance - Decimal(RADII[a.kind] + RADII[site.kind]) / 100
            g1 -= Decimal("0.041677") * (-4*d*d).exp()
            g2 -= Decimal("0.002722") * (-((d-3)**2)/4).exp()
        return ids, float(g1), float(g2)


def close(x, y, label, tolerance=TOL):
    if not abs(x - y) <= tolerance:
        raise ValueError(f"{label} mismatch: {x} vs {y}")


def totals(rows):
    return tuple(math.fsum(column) for column in zip(ZERO, *rows, strict=True))


def reconcile(inter, ligand, receptor):
    by_atom, by_site = totals(ligand), totals(receptor.values())
    for total in (by_atom, by_site):
        close(total[0], inter, "interaction")
        close(math.fsum(total[1:]), inter, "component sum")
    for name, a, b in zip(TERMS, by_atom, by_site, strict=True):
        close(a, b, f"component {name}")


def account(edge, inward, outward, expected):
    if TARGET not in edge or TARGET not in inward or TARGET in outward:
        raise ValueError("wrong contact membership for atom 387")
    for i in edge.keys() | inward.keys():
        for name, a, b in zip(TERMS, edge.get(i, ZERO), inward.get(i, ZERO), strict=True):
            close(a, b, f"inward {i} {name}")
    for i, value in enumerate(expected, 1):
        close(edge[TARGET][i], value, TERMS[i], 1e-13)
    changes = {i: tuple(a-b for a, b in zip(edge.get(i, ZERO), outward.get(i, ZERO), strict=True))
               for i in sorted(edge.keys() | outward.keys()) if i != TARGET}
    others = totals(changes.values())
    delta = totals([edge[TARGET], others])
    residual = delta[0] - expected[1]
    return dict(target=dict(zip(TERMS, edge[TARGET], strict=True)),
                others=dict(zip(TERMS, others, strict=True)),
                changed_others={i: row for i, row in changes.items() if any(row)},
                delta=dict(zip(TERMS, delta, strict=True)),
                residual_after_gauss2=residual, gauss2_only=abs(residual) <= TOL)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f"digest mismatch for {path.name}")
    return raw


def archived(root, data):
    """Read only the six fixed receipts. Never execute paths from an archive."""
    molecules = {}
    for key, (config, original, candidate) in ARCHIVE.items():
        for prefix, expected, binary in (("baseline", original, ORIGINAL),
                                         ("green", candidate, LAUNCHER)):
            path = root / (prefix if key == "edge" else f"{prefix}-{key}")
            raw_config = checked(path / "score.yaml", config)
            sources = [line.split()[0] for line in (path / "sources.sha256").read_text().splitlines()]
            if sources != [config, binary, LIGAND, RECEPTOR] or (path / "exit").read_text() != "0\n":
                raise ValueError("inconsistent archive identity or exit status")
            raw = checked(path / "poses/ligand_ejm42_enriched_1.sdf", expected)
            mol, = Chem.ForwardSDMolSupplier(BytesIO(raw), removeHs=False)
            if mol is None or mol.GetNumAtoms() != 35:
                raise ValueError("invalid TYK2 pose")
            molecules[prefix, key] = mol
        options = yaml.safe_load(raw_config)
        if options["Settings"]["center_z"] != CENTERS[key]:
            raise ValueError("wrong historical plane")
        if key == "edge":
            options["Inputs"] = dict(ligand_dms_full=data/"ligand_ejm42_enriched.dms",
                                     receptor_dms_full=data/"receptor_enriched.dms")
            cfg = resolve(options)
    checked(cfg.ligand, LIGAND)
    checked(cfg.receptor, RECEPTOR)
    return cfg, molecules


def request(cfg, receptor, ligand, params):
    stream = StringIO()
    cfg.header(stream, [0], [ligand], cfg.local)
    write_batch(stream, cfg.grid, receptor, [ligand], cfg.angular)
    forcefield.write(stream, params, cfg, [ligand])
    return stream.getvalue().encode("ascii")


def check_request(initial, changed, sign):
    lines = initial.splitlines(keepends=True)
    fields = lines[3 + TARGET].split()
    z = math.nextafter(float(fields[2]), sign * math.inf)
    fields[2] = repr(z).encode("ascii")
    lines[3 + TARGET] = b" ".join(fields) + b"\n"
    if b"".join(lines) != changed or initial == changed:
        raise ValueError("expected one adjacent RD3 z word")


def run_once(binary, data, path):
    path.mkdir(mode=0o700)
    (path / "request").write_bytes(data)
    (path / "start").write_text(datetime.now(timezone.utc).isoformat())
    try:
        result = subprocess.run([binary], input=data, capture_output=True, timeout=30, cwd=path)
    except subprocess.TimeoutExpired as error:
        (path / "stdout").write_bytes(error.stdout or b"")
        (path / "stderr").write_bytes(error.stderr or b"")
        (path / "exit").write_text("timeout\n")
        raise
    (path / "stdout").write_bytes(result.stdout)
    (path / "stderr").write_bytes(result.stderr)
    (path / "exit").write_text(f"{result.returncode}\n")
    result.check_returncode()
    return result.stdout


def read_response(raw, cfg, lig, layout):
    text = raw.decode("ascii")
    # First enforce the normal host checks, including ascending, in-crop IDs.
    mol, = records(StringIO(text), cfg, [lig], layout)
    stream = StringIO(text)
    stream.readline()
    values = numbers(stream.readline().split(), len(SCALARS))
    inter = values[SCALARS.index("vina_pose_inter")]
    for a in lig.atoms:
        if numbers(stream.readline().split(), 3) != a.xyz:
            raise ValueError("ligand moved in fixed scoring")
    for a in lig.atoms:
        if a.kind:
            stream.readline()
    atoms = [numbers(stream.readline().split(), len(TERMS)) for _ in lig.atoms]
    rows = {}
    for line in stream:
        if line.split() == ["end"]:
            break
        index, *parts = line.split()
        rows[int(index)] = numbers(parts, len(TERMS))
    reconcile(inter, atoms, rows)
    return inter, rows, mol


def compare_printed(archive, lig, replay):
    original = archive["green", "edge"]
    labels = original.GetProp("residue_labels").split()
    printed = {}
    for (arm, key), mol in archive.items():
        if mol.GetProp("residue_labels").split() != labels:
            raise ValueError("different residue order")
        for i, a in enumerate(lig.atoms):
            point = tuple(mol.GetConformer().GetAtomPosition(i))
            if (mol.GetAtomWithIdx(i).GetAtomicNum() != a.element
                    or point != tuple(original.GetConformer().GetAtomPosition(i))
                    or any(abs(x-y) > .00005 for x, y in zip(point, a.xyz, strict=True))):
                raise ValueError("different printed ligand pose")
        score = mol.GetProp("vina_pose_inter")
        target = "outside" if arm == "baseline" and key == "edge" else key
        if score != replay[target].GetProp("vina_pose_inter"):
            raise ValueError(f"archived score mismatch in {arm} {key}")
        printed[f"{arm}-{key}"] = score
    fields = ["residue_labels"] + [f"{p}_{k}" for p in ("atom", "residue") for k in TERMS if k != "elec"]
    for field in fields:
        if original.GetProp(field).split() != replay["edge"].GetProp(field).split():
            raise ValueError(f"archived decomposition mismatch in {field}")
    return printed


def replay(data, archive, program, dest):
    dest.mkdir(mode=0o700)
    binary = (dest/"dock").absolute()
    binary.write_bytes(checked(program, NATIVE))
    binary.chmod(0o500)
    cfg, saved = archived(archive, data)
    rec, = load(cfg.receptor, receptor=True, strict=False)
    lig, = load(cfg.ligand, use_ranges=cfg.use_ranges, strict=False)
    if rec.size != 4667 or lig.size != 35 or rec.atoms[TARGET].residue != ("SER", 23, "A"):
        raise ValueError("unexpected TYK2 indexing")
    params = forcefield.prepare(cfg, [lig], rec)
    lists = verify_rosters(rec.atoms)
    (dest/"rosters.json").write_text(json.dumps(lists))
    initial = request(cfg, rec, lig, params)
    rows, poses, scores, hashes = {}, {}, {}, {}
    for key, sign in (("edge", 0), ("inside", 1), ("outside", -1)):
        site = rec if not sign else replace(rec, atoms=variant(rec.atoms, sign))
        layout = residue_layout(site, cfg.grid)
        if list(layout[1]) != lists[key+"64"]:
            raise ValueError("host and independent rosters differ")
        payload = request(cfg, site, lig, params)
        if sign:
            check_request(initial, payload, sign)
        raw = run_once(binary, payload, dest/key)
        hashes[key] = dict(request=digest(payload), stdout=digest(raw))
        scores[key], rows[key], poses[key] = read_response(raw, cfg, lig, layout)
    printed = compare_printed(saved, lig, poses)
    contacts, g1, g2 = gaussians(rec.atoms[TARGET], lig.atoms)
    audit = account(rows["edge"], rows["inside"], rows["outside"], (g1, g2))
    close(scores["inside"], scores["edge"], "inward score")
    delta = scores["edge"] - scores["outside"]
    close(delta, audit["delta"]["inter_energy"], "interaction difference")
    report = dict(native=NATIVE, historical=ARCHIVE, inputs=[LIGAND, RECEPTOR],
                  analysis=digest(Path(__file__).read_bytes()), hashes=hashes,
                  counts={k: len(v) for k, v in lists.items()}, printed=printed,
                  scores=scores, difference=delta, contacts=contacts, gaussian=[g1, g2], audit=audit)
    (dest/"summary.json").write_text(json.dumps(report, allow_nan=False, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("data", "archive", "program", "dest"):
        parser.add_argument(arg, type=Path)
    replay(**vars(parser.parse_args()))
