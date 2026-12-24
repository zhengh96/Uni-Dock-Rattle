"""Differential validation of the whole-program Rattle pair probe."""
import argparse
import math
import re
from pathlib import Path
import subprocess

from bench.check_numeric import bits, cases, gaussian_result
from bench.run import digest, save


def refused(status, log, obligation, crate="gaussian", function="gaussian_pair"):
    return type(status) is int and status == 1 and failed_goal(log, obligation, crate, function)


def failed_goal(log, obligation, crate, function):
    """Match a goal record in one pinned Rattle TacticFailed diagnostic."""
    header = f"error: `{function}` has goals that its tactic doesn't prove"
    location = rf" +--> (?:[^\s]+/)?{re.escape(crate)}/src/lib\.rt:[1-9]\d*:[1-9]\d*"
    # Rattle uses FIRST_ENSURES for the primary return goal, even when named explicitly.
    name = "returns" if obligation == "value" else f"returns-clause-{obligation}"
    goal = rf" +goal {re.escape(name)}, line [1-9]\d* : .+"
    lines = log.splitlines()
    active = False
    for index, line in enumerate(lines):
        if line == header:
            active = index + 1 < len(lines) and bool(re.fullmatch(location, lines[index + 1]))
        elif not line or line.startswith(("error:", "ERROR:", "Target ")):
            active = False
        elif active and re.fullmatch(goal, line):
            return True
    return False


def check_result(values, words):
    if len(words) != 8 or any(type(w) is not int or not 0 <= w < 2**64 for w in words):
        raise ValueError("expected eight binary64 words")
    errors, composed = gaussian_result(*values, words)
    for error, power in zip(errors, (42, 42, 48, 41), strict=True):
        if error * 2**power > 1:
            raise ValueError("intermediate exceeds its mathematical bound")
    return composed


def inputs():
    for row in cases():
        yield row[0]*(3./8192), row[1]/16384., row[2]/16384.
    for center in (-6., -0., 0., 3., 6.):
        for d in (math.nextafter(center, -math.inf), center, math.nextafter(center, math.inf)):
            if abs(d) <= 6:
                for weights in ((-0.0534, -0.0034), (-0.035579, -0.005156),
                                (-0.041677,-0.002722), (1.,-1.), (-1.,1.)):
                    yield d, *weights


def request(row):
    return " ".join(str(bits(x)) for x in row) + "\n"


def validate(executable, *, pass_fds=()):
    rows = list(inputs())
    probe = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                           capture_output=True, check=True, timeout=90, pass_fds=pass_fds)
    maxima = [0.] * 3
    for row, line in zip(rows, probe.stdout.splitlines(), strict=True):
        result = check_result(row, list(map(int, line.split())))
        maxima = list(map(max, maxima, result))
    failures = (request((math.nan, 0., 0.)), request((math.inf, 0., 0.)),
                request((math.nextafter(6., math.inf), 0., 0.)),
                request((0., math.nextafter(-1., -math.inf), 0.)),
                request((0., 0., 2.)), "0 0 0 0\n", "0 0\n", "junk\n")
    for payload in failures:
        result = subprocess.run([executable], input=payload, text=True, capture_output=True,
                                timeout=10, pass_fds=pass_fds)
        if result.returncode != 2 or result.stdout:
            raise ValueError("pair probe accepted an invalid input")
    return dict(executable=digest(executable), tested=len(rows), rejected=len(failures),
                max_exp_ulps=maxima[0], max_energy_error=maxima[1], max_radial_error=maxima[2])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("probe", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    save(validate(args.probe.resolve(strict=True)), args.output)
