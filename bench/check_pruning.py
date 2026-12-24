"""Compare early threshold decisions against a full correctly ordered binary64 sum."""

import math
import random
import subprocess

from bench.check_reduction import word


def cases():
    for xs in ([], [0.], [1., 0.], [5e-324, 5e-324], [1., 2.**-54, 2.**-54], [8.]*1024):
        s = 0.
        for x in xs:
            s += x
        for t in (0., math.nextafter(s, 0.), s, math.nextafter(s, math.inf)):
            yield t, xs
    rng = random.Random(1445)
    for _ in range(1024):
        xs = [rng.random()**2*100 for _ in range(rng.randint(1, 128))]
        yield rng.uniform(0., 5000.), xs


def packet(t, xs):
    return " ".join(["cut", str(word(t)), *(str(word(x)) for x in xs)]) + "\n"


def check(binary):
    data = list(cases())
    result = subprocess.run([binary], input="".join(packet(*r) for r in data),
                            capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise ValueError(f"pruning probe returned {result.returncode}")
    counts = dict(accepted=0, rejected=0, ties=0)
    for (t, xs), answer in zip(data, result.stdout.splitlines(), strict=True):
        total = 0.
        for x in xs:
            total += x
        if str(int(total < t)) != answer:
            raise ValueError("early cutoff disagrees with full sum")
        counts["accepted" if total < t else "rejected"] += 1
        counts["ties"] += int(t == total)
    # Late invalid data must still be rejected after an early cutoff.
    for bad in ((1., [2., -1.]), (-1., [0.]), (0., [3., math.nan]), (math.inf, [1.]),
                (1., [1e308, 1e308])):
        result = subprocess.run([binary], input=packet(*bad), capture_output=True, text=True, timeout=10)
        if result.returncode != 2 or result.stdout:
            raise ValueError("invalid pruning probe succeeded")
    return counts
