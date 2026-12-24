"""Replay UDR-TAILHOST02 against the existing RINGOVERLAP01 Search image."""
import argparse
import hashlib
import math
from pathlib import Path
import struct
import subprocess


STEP = 2**-16
ELF = "d0f2f41679948ec01efdef88f7de8c95022027f1cb811e28830da611e45ace6d"
BINARY = "e5f192b997a57b1a626655ce8583c3ce758efd05f8c133d5fc3d4f5d0bdf223a"
SOURCES = "6c183f23a015d58b38af281e185e07e25dd6f2fe9bc0021ffc557989ba3c0a82"
DEPENDENCIES = {
    "external/rattle+/rattle": "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0",
    "physics/physics.rti": "d6c31c9fb36df987fdf009857fea51b638ab52843a61b2a71cbdad2022b2f1be",
    "physics/physics.rtb": "f392b92248ec2a10a34333ff0d51e9ed715461572050776588fabad84a353eb8",
    "physics/physics.contracts": "c44bfbbc0f5543f1b22c8efab4c502f1c31388d6f802483f817ac30a37c13105",
    "physics/physics.theorem": "581f8dd5466a0bbd08dd01eeecf4f8fe0ed0ae3b36ca84ef19036ebada877fce",
}


def require_digest(path, expected):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError("unexpected digest for " + path.name)


def authenticate(root):
    saved = root / "observed"
    build = root / "build"
    program = saved / "enum_probe"
    require_digest(program, ELF)
    for name, digest in (("binary.sha256", BINARY), ("sources.sha256", SOURCES)):
        index = saved / name
        require_digest(index, digest)
        for row in index.read_text().splitlines():
            pin, file = row.split()
            require_digest(build / file, pin)
    artifacts = build / "bazel-out/k8-fastbuild/bin"
    require_digest(artifacts / "enum_probe/enum_probe.verdict", ELF)
    for name, pin in DEPENDENCIES.items():
        require_digest(artifacts / name, pin)
    if (root / "exit").read_text() != "0\n":
        raise ValueError("original job did not succeed")
    return program


# Gradient offsets are zero based and exclude the energy.
MOTIONS = [(name, range(axis, 18, 3)) for axis, name in enumerate("xyz")] + [
    (name, (index,)) for name in ("plus", "minus") for index in (5, 19)]
RINGS = {
    "anchor": "", "zero": "O", "tiny": "T", "small_first": "TOL", "large_first": "LOT",
    "x": "L", "y": "L", "z": "L", "plus": "L", "minus": "L",
}


def request(name, indices=(), shift=0.):
    xyz = [-1, 0, 0, -1, 1, 0, 1, 1, 0, 1, 0, 0, 1, -1, 0, -1, -1, 0]
    penalty = []
    if name in ("plus", "minus"):
        xyz.extend([1, 0, 1 if name == "plus" else -1])
        penalty = ["1 0 3 6 2 0 2"]
    elif name in ("small_first", "large_first"):
        penalty = ["0 1 2 3 1 0 2"]
    for index in indices:
        xyz[index] += shift
    lines = ["RD3 -8 -8 -8 8 0.5 8 0", "1 0 0 0 0", "32 0 0 6 0 2 0 0", "1",
             f"{len(xyz)//3} 0 0 0 {len(penalty)}"]
    lines.extend(f"{x} {y} {z} 6 0 2 0 1" for x, y, z in zip(*[iter(xyz)]*3, strict=True))
    rings = RINGS[name]
    lines.extend([*penalty, f"1 {len(rings)}", f"0 -1 0 1 {2/3} 1"])
    target = {"x": "3 0 0", "y": "0 3 0"}.get(name, "0 0 3")
    for role in rings:
        normal = "1 0 0" if role == "O" else "0 0 1"
        strength = {"T": 2**-48 / 3, "O": 1, "L": 20}[role]
        lines.append(f"6 0 1 2 3 4 5 {target} {normal} {strength}")
    return " ".join(lines + ["0"]) + "\n"


def requests():
    rows = [request(name) for name in RINGS]
    rows.extend(request(name, indices, h) for name, indices in MOTIONS for h in (-STEP, STEP))
    return "".join(rows).encode("ascii")


def centers():
    """Analytic values at normal alignment, zero tilt and exact wall offsets."""
    fields = {}
    for name in RINGS:
        field = [0.] * 18
        field[4] = field[7] = 10.
        field[2] = -7.5
        energy = 15.
        if name == "tiny":
            for i in range(5, 18, 3):
                field[i] = -(2**-50) / 6
        elif name not in ("anchor", "zero"):
            axis = {"x": 0, "y": 1}.get(name, 2)
            for i in range(axis, 18, 3):
                field[i] -= 2.5
            energy = 0.
            if name in ("small_first", "large_first"):
                energy = 1. if name == "small_first" else 1. - 2**-50
            if name in ("plus", "minus"):
                sign = 1 if name == "plus" else -1
                field[2] += sign * 0.5
                field[5] -= sign * 0.5
                field[10] = 0.5
                field.extend([0., -0.5, 0.])
                energy = math.nextafter(.5, 0.)
        fields[name] = [energy, *field]
    return fields


def bits(value):
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def check(data):
    rows = data.splitlines()
    central = centers()
    names = list(central) + [name for name, _ in MOTIONS for _ in range(2)]
    result = []
    for name, line in zip(names, rows, strict=True):
        words = list(map(int, line.split()))
        if len(words) != len(central[name]) or any(not 0 <= w < 2**64 for w in words):
            raise ValueError("invalid response width or word")
        values = [struct.unpack(">d", w.to_bytes(8, "big"))[0] for w in words]
        if not all(map(math.isfinite, values)):
            raise ValueError("nonfinite response")
        if len(result) < len(central) and words != list(map(bits, central[name])):
            raise ValueError(f"energy or derivative mismatch in {name}")
        result.append(values)
    errors = []
    for j, (name, indices) in enumerate(MOTIONS):
        lo, hi = result[len(central)+2*j:len(central)+2*j+2]
        gradient = result[names.index(name)][1:]
        estimate = (hi[0] - lo[0]) / (2 * STEP)
        error = abs(estimate - sum(gradient[i] for i in indices))
        if error > 2**-25:
            raise ValueError(f"directional derivative mismatch in {name}")
        errors.append(error)
    return max(errors)


def capture(root, out):
    program = authenticate(root)
    out.mkdir()
    raw = requests()
    (out / "request").write_bytes(raw)
    run = subprocess.run([program], input=raw, capture_output=True, timeout=15)
    (out / "stdout").write_bytes(run.stdout)
    (out / "stderr").write_bytes(run.stderr)
    (out / "exit").write_text(f"{run.returncode}\n")
    run.check_returncode()
    if run.stderr:
        raise ValueError("unexpected diagnostic")
    error = check(run.stdout)
    print("maximum absolute difference", error)
    print("request", hashlib.sha256(raw).hexdigest())
    print("stdout", hashlib.sha256(run.stdout).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    capture(args.export, args.output)
