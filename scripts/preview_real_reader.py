"""Check two recorded single-ligand searches against pinned inputs and numerical replies."""
import argparse
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import sqlite3
import sys

from rdkit import Chem
import yaml

if __package__:
    from . import preview_user
else:
    # Isolated Python (-I) omits the trusted reader directory.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import preview_user

require = preview_user.require


def regular(path):
    require(path.is_file() and not path.is_symlink(), "expected a regular file")
    raw = path.read_bytes()
    require(raw, "empty file")
    return raw


def repeated(first, second, name):
    left, right = first / name, second / name
    raw = regular(left)
    require(raw == regular(right) and not left.samefile(right), f"expected two equal copies of {name}")
    return raw


def settings(raw, pin):
    require(sha256(raw).hexdigest() == pin, "wrong configuration digest")
    cfg = yaml.safe_load(raw)
    # A narrow, reproducible subset avoids ambiguous keys and number spellings.
    require(isinstance(cfg, dict) and yaml.safe_dump(cfg, sort_keys=False).encode() == raw,
            "expected a canonical PyYAML configuration")
    section, advanced = cfg["Settings"], cfg["Advanced"]
    require(section["task"] == "screen" and cfg["Outputs"] == {"dir": "out"}
            and type(cfg["Hardware"]["ncpu"]) is int and cfg["Hardware"]["ncpu"] == 1
            and set(cfg["Inputs"]) == {"ligand_dms_full", "receptor_dms_full"}
            and not section.get("constraint_docking") and not advanced.get("ff_minimize_steps")
            and "bias" not in cfg and "bias" not in advanced,
            "expected an ordinary single-CPU screen")
    require(type(advanced["seed"]) is int and type(advanced["num_pose"]) is int
            and advanced["num_pose"] > 0, "expected explicit seed and pose limit")
    return cfg


def check_header(request, cfg, atoms):
    """Compare principal search controls. The remaining request bytes must repeat."""
    line, box, body = request.decode("ascii").split("\n", 2)
    a, s = cfg["Advanced"], cfg["Settings"]
    local = a.get("opt_steps", -1)
    if local < 0:
        local = (25 + atoms) // 3
    mode = s["search_mode"]
    chains, steps = {"fast": (64, 20), "balance": (128, 30), "detail": (256, 40),
                     "free": (a.get("exhaustiveness", 128), a.get("mc_steps", 0))}[mode]
    require(chains > 0 and steps > 0 and a.get("randomize", True) is True and body.strip(),
            "expected a randomized nonempty search")
    head = line.split()
    expected = ["DOCK3", 1, a["seed"] % (1 << 64), chains, steps, local, a.get("refine_steps", 5), 1, 0]
    require(len(head) == 25 and head[:9] == list(map(str, expected))
            and list(map(float, head[9:11])) == [a.get("rmsd_limit", 1.), a.get("energy_range", 10.)]
            and head[11:14] == [str(a.get("rescore_pool", 10)), str(a["num_pose"]),
                                str(int(s.get("decomp", False)))]
            and list(map(float, head[14:16])) == [s.get("inner_box", 0.), a.get("bias_k", .3)]
            and head[16] == "no" and list(map(float, head[17:20])) == [30., 3., 1.]
            and head[20:] == ["0"] * 5,
            "wrong search header or unsupported weights or mask")
    bounds = [float(s["center_" + k]) + sign * float(s["size_" + k]) / 2
              for sign in (-1, 1) for k in "xyz"]
    row = box.split()
    require(len(row) == 8 and row[0] == "RD3" and all(map(math.isfinite, bounds))
            and list(map(float, row[1:7])) == bounds and row[7] == str(int(s.get("angular_hbond", True))),
            "wrong search box")


def check_response(raw, sdf, count, decomp):
    stream = io.BytesIO(raw)
    require(stream.readline().split() == [b"poses", b"0", str(count).encode()], "reply pose count mismatch")

    def numbers(n):
        fields = stream.readline().split()
        require(len(fields) == n, "wrong reply row width")
        values = list(map(float, fields))
        require(all(map(math.isfinite, values)), "nonfinite reply")
        return values

    with Chem.ForwardSDMolSupplier(io.BytesIO(sdf), sanitize=False, removeHs=False) as reader:
        for _, mol in zip(range(count), reader, strict=True):
            require(mol is not None, "invalid SDF")
            scores = numbers(21)
            keys = ("pose_score", "affinity_score", "intra_inter", "intra",
                    "inter", "box_penalty", "torsion_number_energy")
            require(mol.HasProp("vina_pose_intra") == decomp, "different decomposition option")
            for i, key in enumerate(keys + (preview_user.COMPONENTS if decomp else ())):
                require(mol.GetProp("vina_" + key) == f"{scores[i]:.3f}", f"wrong {key} in SDF")
            for i, key in enumerate(preview_user.LABELS, 10):
                require(mol.GetProp("ud2_" + key) == f"{scores[i]:.3f}", f"wrong {key} in SDF")
            conf = mol.GetConformer()
            for atom in range(mol.GetNumAtoms()):
                for actual, expected in zip(conf.GetAtomPosition(atom), numbers(3), strict=True):
                    require(abs(actual - expected) <= .00005 + 2 * math.ulp(expected),
                            "coordinate differs from reply")
            require(scores[18] == mol.GetNumHeavyAtoms(), "wrong reply heavy atom count")
            for _ in range(mol.GetNumHeavyAtoms()):
                numbers(5)
            if decomp:
                for _ in mol.GetAtoms():
                    numbers(9)
                while True:
                    fields = stream.readline().split()
                    if fields == [b"end"]:
                        break
                    require(len(fields) == 10 and fields[0].isdigit()
                            and all(math.isfinite(float(x)) for x in fields[1:]), "invalid decomposition")
            tail = stream.readline().split()
            if tail == [b"none"]:
                require(not mol.HasProp("ff_total_energy"), "unexpected force field")
            else:
                require(len(tail) == 6 and tail[0] == b"ff" and stream.readline().split() == [b"terms"],
                        "expected static force field")
                for key, token in zip(preview_user.FF_SCORES, tail[1:], strict=True):
                    require(mol.HasProp(key) and mol.GetProp(key) == f"{float(token):.3f}", "wrong FF score")
                if decomp:
                    for _ in mol.GetAtoms():
                        numbers(8)
    require(not stream.read().strip(), "trailing reply data")


def check(first, second, *, config_sha256, ligand_sha256, receptor_sha256):
    config = repeated(first, second, "input.yaml")
    cfg = settings(config, config_sha256)
    for work in (first, second):
        for key, pin in (("ligand", ligand_sha256), ("receptor", receptor_sha256)):
            path = work / cfg["Inputs"][key + "_dms_full"]
            require(sha256(regular(path)).hexdigest() == pin, f"wrong {key} digest")
    ligand = first / cfg["Inputs"]["ligand_dms_full"]
    advanced = cfg["Advanced"]
    report = preview_user.check(ligand, first / "out", second / "out",
                                ligand_sha256=ligand_sha256, num_pose=advanced["num_pose"])
    request = repeated(first, second, "request")
    response = repeated(first, second, "response")
    check_header(request, cfg, len(preview_user.graph(regular(ligand))[1]))
    sdf = regular(first / "out" / (ligand.stem + "_1.sdf"))
    check_response(response, sdf, report["count"], cfg["Settings"].get("decomp", False))
    report.update(schema="preview-real-reader-v1", config_sha256=config_sha256, seed=advanced["seed"],
                  receptor_sha256=receptor_sha256, request_sha256=sha256(request).hexdigest(),
                  response_sha256=sha256(response).hexdigest())
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    for name in ("config", "ligand", "receptor"):
        parser.add_argument("--" + name + "-sha256", required=True)
    try:
        print(json.dumps(check(**vars(parser.parse_args())), sort_keys=True, allow_nan=False))
    except (KeyError, TypeError, ValueError, OSError, OverflowError, sqlite3.Error, yaml.YAMLError) as exc:
        parser.error(str(exc))
