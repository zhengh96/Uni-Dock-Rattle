"""Paired Linux development replay with electrostatics disabled and enabled."""
from argparse import ArgumentParser
from pathlib import Path
import shutil

from bench import profile_panel
from bench.run import config, digest, save


# SHA-256 of the ordinary and charged numerical requests sent via the YAML dispatcher.
REQUESTS = {
    "1G9V": ("31242398d6d6d95c8849455b97bb16b09eee143a2769a58dc6a58c8ce5d50275",
             "7d69b06948d9630bf3a9fd00e1bf4f3a386e814fafc9cb8a37be5452d915cf0f"),
    "1S19": ("d17f195111514c8ac375ee22e7913827274f0051acab7282e73e318b23e41cb6",
             "826af67ce5f3484c759cd277f6e993941bc89ad7be982a94f9f786b49d500b03"),
    "2BSM": ("9d536ef2a5b035e20c9cd2797915be65826c5b3ae4acee5a2a129ec93ce4d2d3",
             "0a73a25d48896bd587510b77127cd518a213f20d130c17fad878f8c9e9e7a9e4"),
}


def settings(path, active, *, grid=None):
    cfg = config(path, profile_panel.SEED, grid=grid)
    if active:
        for key in ("score_weights", "rescore_weights", "affinity_weights"):
            cfg["Settings"][key] = dict(elec=.21, elec_charged_scale=.65)
    return cfg


def check(name, before, after):
    for rows in (before, after):
        if tuple(x["request"] for x in rows) != REQUESTS[name]:
            raise ValueError(f"unexpected requests for {name}")
        for key in ("response", "sdf"):
            if rows[0][key] == rows[1][key]:
                raise ValueError(f"unchanged {key} after enabling electrostatics for {name}")
    for old, new in zip(before, after, strict=True):
        profile_panel.compare(old, new)


def replay(inputs, before, after, dest):
    dest.mkdir()
    programs = {"before": digest(before), "after": digest(after)}
    if programs["before"] == programs["after"]:
        raise ValueError("identical development binaries")
    trials = {}
    for label, source in (("before", before), ("after", after)):
        arm = dest / label
        arm.mkdir()
        shutil.copy2(source, arm / "dock")
        runs = trials[label] = {}
        for name in profile_panel.SYSTEMS:
            outcomes = runs[name] = []
            for flag in (False, True):
                work = arm / name / ("enabled" if flag else "disabled")
                work.mkdir(parents=True)
                cfg = settings(inputs / "Astex" / name, flag)
                outcomes.append(profile_panel.run(work, "plain", cfg, arm))
        if digest(arm / "dock") != programs[label]:
            raise ValueError(f"changed binary for {label}")
    for name in profile_panel.SYSTEMS:
        check(name, trials["before"][name], trials["after"][name])
    save(dict(programs=programs, trials=trials), dest / "results.json")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("inputs", "before", "after", "dest"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    replay(*(arg.resolve() for arg in (args.inputs, args.before, args.after, args.dest)))
