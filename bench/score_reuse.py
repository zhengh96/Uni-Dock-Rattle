"""Alternate old/new numeric programs on frozen TYK2 and Astex requests."""
import argparse
from pathlib import Path

import yaml

from bench.corpus import check_roster
from bench.profile_grid import profile
from bench.run import config, save
from bench.tyk2 import CASES


def requests(tyk, inputs, stage):
    files = {p.parent.name: p for p in tyk.glob("*/input.yaml")}
    if files.keys() != CASES.keys():
        raise ValueError("need all TYK2 smoke cases")
    astex = sorted(path.parent for path in (inputs / "Astex").glob("*/grid.json"))
    check_roster("Astex", [f"Astex/{p.name}" for p in astex])
    groups = {"tyk2": [], "decomp": [], "astex": []}

    def add(key, name, request):
        path = stage / key / name / "input.yaml"
        path.parent.mkdir(parents=True, exist_ok=False)
        path.write_text(yaml.safe_dump(request))
        groups[key].append(path)

    for name, path in sorted(files.items()):
        request = yaml.safe_load(path.read_text())
        for key in ("tyk2", "decomp"):
            request["Settings"]["decomp"] = key == "decomp"
            add(key, name, request)
    for folder in astex:
        request = config(folder.resolve(), 1234567)
        request["Settings"].update(task="score", decomp=False)
        add("astex", folder.name, request)
    return groups


def summarize(cases):
    if not cases or len({row["system"] for row in cases}) != len(cases):
        raise ValueError("incomplete panel")
    for row in cases:
        if (len(row["pairs"]) != 2 or any(len(pair) != 2 for pair in row["pairs"])
                or len({p["output"] for pair in row["pairs"] for p in pair}) != 1):
            raise ValueError("inconsistent program responses")
    a, b = (sum(row["cpu_median"][j] for row in cases) for j in (0, 1))
    return dict(cpu_sums=[a, b], ratio=a/b,
                slower=[row["system"] for row in cases if row["cpu_median"][1] > row["cpu_median"][0]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("before", "after", "tyk", "inputs", "stage"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = {}
    for key, configs in requests(args.tyk, args.inputs, args.stage).items():
        row = profile(args.before, args.after, configs, 2)
        result[key] = dict(row, summary=summarize(row["trials"]))
        save(result, args.stage / "timing.json")
