"""Replay the exposed UDR-STEP-COST01 native comparison on Linux."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import time


PROGRAMS = {
    "A": "47387ab9894bc1f7b7370820580a9d496f87cd424cd65e93c722ffad567ce7b2",
    "B": "386c49b2fe86284d3abb534310a53b2c8cb99275449f885498869f6af4922f04",
}
PINS = {
    "1G9V": ("31242398d6d6d95c8849455b97bb16b09eee143a2769a58dc6a58c8ce5d50275",
             "f97efcbd007dab36ebed0fb0e4a82b017d14bb798882b546614dbbd2122884d7"),
    "1S19": ("d17f195111514c8ac375ee22e7913827274f0051acab7282e73e318b23e41cb6",
             "e5ab44c4a1c9fce9ad592d4b4f0ad861ebadb7a3d0a4d9f768b1946c470eb1d4"),
    "2BSM": ("9d536ef2a5b035e20c9cd2797915be65826c5b3ae4acee5a2a129ec93ce4d2d3",
             "85aaff01aed910a9b5585bdf03eca443dab9f8bf2f69570ae006059336fe86a8"),
}
ORDER = [(case, r, arm) for case in PINS
         for r, order in enumerate(("AB", "BA", "BA", "AB")) for arm in order]


def summarize(rows):
    if [(x["case"], x["round"], x["arm"]) for x in rows] != ORDER:
        raise ValueError("incomplete or reordered measurement")
    for x in rows:
        if x["exit"] != 0 or x["matched"] is not True or any(
                not math.isfinite(x[k]) or x[k] <= 0 for k in ("cpu", "wall")):
            raise ValueError("invalid invocation")

    def ratios(group):
        return {k: math.fsum(x[k] for x in group if x["arm"] == "B") /
                   math.fsum(x[k] for x in group if x["arm"] == "A")
                for k in ("cpu", "wall")}

    return dict(**ratios(rows), cases={k: ratios([x for x in rows if x["case"] == k]) for k in PINS},
                pairs=[dict(case=rows[i]["case"], round=rows[i]["round"], **ratios(rows[i:i+2]))
                       for i in range(0, len(rows), 2)])


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def validate(programs, panel):
    if os.sched_getaffinity(0) != {8} or {k: digest(v) for k, v in programs.items()} != PROGRAMS:
        raise ValueError("unexpected CPU or executable")
    for case, (request, response) in PINS.items():
        if (digest(panel / (case + ".request")) != request
                or digest(panel / (case + ".response")) != response):
            raise ValueError("input or reference drift")


def save(path, fields):
    with path.open("x") as stream:
        json.dump(fields, stream, allow_nan=False, indent=2)
        stream.write("\n")


def measure(before, after, panel, dest):
    programs = dict(A=before.resolve(strict=True), B=after.resolve(strict=True))
    validate(programs, panel)
    dest.mkdir()
    save(dest / "plan.json", dict(start_ns=time.time_ns(), cpu=8, load=os.getloadavg(),
         order=ORDER, programs=PROGRAMS, pins=PINS, source=digest(Path(__file__)),
         online=Path("/sys/devices/system/cpu/online").read_text().strip()))
    (dest / "cpu.txt").write_bytes(subprocess.check_output(["lscpu"]))
    rows = []
    for case, r, arm in ORDER:
        validate(programs, panel)
        root = dest / f"{case}-{r}-{arm}"
        root.mkdir()
        item = dict(case=case, round=r, arm=arm, start_ns=time.time_ns(), load=os.getloadavg())
        with ((panel / (case + ".request")).open("rb") as src,
              (root / "response").open("xb") as out, (root / "stderr").open("xb") as err):
            initial = resource.getrusage(resource.RUSAGE_CHILDREN)
            start = time.perf_counter_ns()
            try:
                run = subprocess.run([programs[arm]], stdin=src, stdout=out, stderr=err, timeout=180)
            except (OSError, subprocess.TimeoutExpired) as exc:
                save(root / "failure.json", dict(**item, error=type(exc).__name__, message=str(exc)))
                raise
            elapsed = time.perf_counter_ns() - start
            end = resource.getrusage(resource.RUSAGE_CHILDREN)
        user, system = end.ru_utime - initial.ru_utime, end.ru_stime - initial.ru_stime
        response = digest(root / "response")
        item.update(cpu=user + system, user=user, system=system, wall=elapsed / 1e9,
                    exit=run.returncode, response=response, matched=response == PINS[case][1])
        save(root / "result.json", item)
        run.check_returncode()
        if not item["matched"]:
            raise ValueError(f"changed output in {root.name}")
        rows.append(item)
        print(case, r, arm, item["cpu"], flush=True)
    validate(programs, panel)
    save(dest / "summary.json", dict(rows=rows, ratios=summarize(rows), end_ns=time.time_ns()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "after", "panel", "dest"):
        parser.add_argument(key, type=Path)
    measure(**vars(parser.parse_args()))
