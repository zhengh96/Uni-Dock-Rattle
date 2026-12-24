"""Resolve CLI and Python API policies before serializing a numeric request."""

from dataclasses import dataclass
import math
import os
from pathlib import Path


CLI_MODES = {"fast": (64, 20), "balance": (128, 30), "detail": (256, 40)}
API_MODES = {"fast": (64, 30, 3), "balance": (64, 200, 5), "detail": (512, 300, 5)}
WEIGHTS = frozenset(("gauss1", "gauss2", "repulsion", "hydrophobic", "hbond", "intra", "elec",
                     "elec_charged_scale", "arom_contact", "polar_env", "torsion_strain"))


def mapping(value, key):
    if not isinstance(value, dict):
        raise ValueError(f"{key} must be a mapping")
    return value


def integer(x, name, minimum=None):
    if isinstance(x, bool) or not isinstance(x, (int, str)):
        raise ValueError(f"{name} must be an integer")
    n = int(x)
    if minimum is not None and n < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return n


def flag(x):
    if isinstance(x, bool):
        return x
    if str(x).lower() in ("yes", "true", "1", "on"):
        return True
    if str(x).lower() in ("no", "false", "0", "off"):
        return False
    raise ValueError(f"invalid boolean {x!r}")


def number(value):
    if isinstance(value, bool) or not math.isfinite(float(value)):
        raise ValueError(f"invalid numeric value {value!r}")
    return float(value)


def overrides(settings, key):
    entries = mapping(settings.get(key, {}), key)
    if unknown := set(entries) - WEIGHTS:
        raise ValueError(f"unknown {key} parameters {unknown}")
    return {k: number(v) for k, v in entries.items()}


@dataclass(frozen=True, slots=True)
class Config:
    ligand: Path
    receptor: Path
    selected: Path | None
    output: Path
    task: str
    ncpu: int
    grid: dict
    inner: float
    angular: bool
    fixed: bool
    use_ranges: bool
    decomp: bool
    chains: int
    steps: int
    local: int
    refine: int
    randomize: bool
    rmsd: float
    energy_range: float
    count: int
    pool: int
    seed: int
    bias: str
    bias_k: float
    ring: tuple[float, float, float]
    weights: tuple[dict, dict, dict]
    cluster: list
    constrained: list
    ff_steps: int
    ff_mode: int
    ff_files: tuple[Path, Path]

    def header(self, out, indices, molecules, local, workers=1):
        print("SELECTED3" if self.selected else "DOCK3", workers, self.seed % (1 << 64),
              self.chains, self.steps, local, self.refine,
              int(self.randomize), int(self.fixed), self.rmsd, self.energy_range, self.pool,
              self.count, int(self.decomp), self.inner, self.bias_k, self.bias, *self.ring,
              end=" ", file=out)
        for entries in self.weights:
            print(len(entries), *(v for k, value in entries.items() for v in (value, k)), end=" ", file=out)
        for idx, mol in zip(indices, molecules, strict=True):
            atoms = (self.cluster[idx] or []) if idx < len(self.cluster) else []
            if any(type(i) is not int or i < 0 or i >= mol.size for i in atoms):
                raise ValueError(f"invalid clustering atom for {mol.name}")
            print(idx, len(atoms), *atoms, end=" ", file=out)
        print(file=out)


def resolve(config, *, api=False):
    mapping(config, "config")
    inputs = mapping(config["Inputs"], "Inputs")
    s = mapping(config["Settings"], "Settings")
    a = mapping(config.get("Advanced", {}), "Advanced")
    hardware = mapping(config.get("Hardware", {}), "Hardware")
    cpu = integer(hardware.get("ncpu", 0), "ncpu", 0)
    available = os.cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        available = min(available, len(os.sched_getaffinity(0)))
    cpu = min(cpu or available, available)
    paths = [inputs[k] for k in ("ligand_dms_full", "receptor_dms_full")]
    if not all(paths):
        raise ValueError("two DMS paths required")
    ligand, receptor = map(Path, paths)
    selected = Path(inputs["selected_poses"]) if inputs.get("selected_poses") else None
    directory = os.fspath(config["Outputs"]["dir"])
    # Path("") becomes ".", which can replace a prior SDF in the working directory.
    if directory == "":
        raise ValueError("Outputs.dir cannot be empty (use '.' for the current directory)")
    output = Path(directory)
    grid = {f"{k}_{axis}": number(s[f"{k}_{axis}"]) for k in ("center", "size") for axis in "xyz"}
    if min(grid["size_" + axis] for axis in "xyz") <= 0:
        raise ValueError("empty pocket")
    task = s.get("task", "screen")
    mode = s.get("search_mode", "balance")
    chains = integer(a.get("exhaustiveness", 128), "exhaustiveness", 1)
    steps = integer(a.get("mc_steps", 0), "mc_steps", 0)
    local = integer(a.get("opt_steps", -1), "opt_steps")
    refine = integer(a.get("refine_steps", 5), "refine_steps", 0)
    if mode != "free":
        if mode not in CLI_MODES:
            raise ValueError(f"unsupported search mode {mode}")
        if api:
            chains, steps, local = API_MODES[mode]
        else:
            chains, steps = CLI_MODES[mode]
    fixed = flag(s.get("constraint_docking", False))
    randomize = flag(a.get("randomize", True)) and (api or not fixed)
    count = integer(a.get("num_pose", 10), "num_pose", 1)
    pool = integer(a.get("rescore_pool", 10), "rescore_pool", 0)
    rmsd = number(a.get("rmsd_limit", 1))
    window = number(a.get("energy_range", 10))
    if integer(a.get("rng_period", 0), "rng_period", 0):
        raise ValueError("the CPU backend does not implement rng_period")
    if selected and task != "score":
        raise ValueError("selected_poses requires score")
    if task == "score":
        randomize = False
        chains = count = count if selected else 1
        steps = local = refine = 0
        rmsd = window = 999.0
    elif task == "optimize":
        randomize = False
        chains = count = 1
        steps = local = 0
        rmsd, window = 0.0, 1e9
    elif task == "mc":
        randomize = True
        local = refine = 0
    elif task == "randomize":
        randomize = True
        steps = local = refine = 0
        count = chains
        rmsd, window = 0.0, 1e9
    elif task not in ("screen", "benchmark_one"):
        raise ValueError(f"unknown task {task}")
    if window < 0 or rmsd < 0:
        raise ValueError("rmsd_limit and energy_range must be nonnegative")
    bias = mapping(config.get("bias", {}), "bias")
    kind = bias.get("type", a.get("bias", "no"))
    if kind is False:  # YAML 1.1 parses unquoted 'no' as false.
        kind = "no"
    if kind not in ("no", "pos", "align"):
        raise ValueError("invalid bias type")
    scale = number(bias.get("k", a.get("bias_k", 0.3)))
    ring = mapping(bias.get("ring", {}), "bias.ring")
    ff_steps = integer(a.get("ff_minimize_steps", 0), "ff_minimize_steps", 0)
    ff_mode = integer(a.get("ff_minimize_mode", 0), "ff_minimize_mode")
    if ff_mode not in (0, 1) or (ff_mode and not ff_steps):
        raise ValueError("invalid force field minimization mode or step count")
    return Config(ligand, receptor, selected, output, task, cpu, grid, number(s.get("inner_box", 0)),
                  flag(s.get("angular_hbond", True)), fixed, flag(a.get("tor_lib", True)),
                  flag(s.get("decomp", False)), chains, steps, local, refine, randomize,
                  rmsd, window, count, pool, integer(a.get("seed", 12345), "seed"), kind, scale,
                  (number(ring.get("k", 30)), number(ring.get("s", 3)), number(ring.get("d0", 1))),
                  tuple(overrides(s, key) for key in ("score_weights", "rescore_weights", "affinity_weights")),
                  a.get("cluster_atom_indices", []), a.get("constrained_atom_indices", []),
                  ff_steps, ff_mode, (Path(a.get("ligand_dms") or ligand), Path(a.get("protein_dms") or receptor)))
