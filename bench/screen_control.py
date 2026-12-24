"""Self-comparison with synthetic tied scores. No engine is executed."""

import argparse
from copy import deepcopy
from pathlib import Path

import numpy as np

from bench.corpus import SCREENS, SHA
from bench.paired_screen import BOOT_SEED, FIELDS, METRICS, MODES, SEEDS, compare, read
from bench.run import digest, save
from bench.screen import summarize


def require_null(result):
    checks = 0
    for panel in [*result["groups"].values(), result["mean"]]:
        for mode in MODES:
            for field in FIELDS:
                for name in METRICS:
                    r = panel[mode][field][name]
                    if (r["reference"] != r["candidate"] or r["delta"] != 0
                            or r["one_sided_lower95"] != 0 or r["percentile95"] != [0, 0]):
                        raise ValueError(f"nonzero self-comparison for {mode}/{field}/{name}")
                    checks += 1
    return checks


def control(path):
    metadata = read(path)
    if metadata["archive"] != SHA or metadata["errors"]:
        raise ValueError("invalid manifest")
    source = {g: metadata["systems"][g]["molecules"] for g in SCREENS}
    rng = np.random.Generator(np.random.PCG64(7691))
    panels = {}
    for g, rows in source.items():
        for seed in SEEDS:
            table = {k: dict(**v, poses=1, pose=int(rng.integers(20)), affinity=int(rng.integers(80)))
                     for k, v in sorted(rows.items())}
            panels[f"{g}/{seed}"] = dict(records=table, summary={f: summarize(table, f) for f in FIELDS})
    r = compare(source, panels, deepcopy(panels), 10_000)
    return dict(control="Synthetic tied scores, identical copies. No docking or science outcome.",
                manifest=digest(path), archive_in_manifest=SHA, seeds=SEEDS,
                records={g: len(rows) for g, rows in source.items()},
                structures=r["structures"], strata=r["strata"], zero_contrasts=require_null(r),
                bootstrap_seed=BOOT_SEED, synthetic_seed=7691, samples=10_000, numpy=np.__version__)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    save(control(args.manifest), args.out)
