"""ORDER01. Independently rank, cluster and rescore one-site wall cases."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, permutations, product, zip_longest
import json
from math import copysign, inf, isfinite, isnan
from pathlib import Path
import subprocess
import sys

from bench.shortlist_tail import bits, line


RAW, FIXED, FREE, CHAINS = range(4)


@dataclass(frozen=True)
class Case:
    mode: int
    rows: tuple[tuple[float, float], ...]
    order: tuple[int, ...]
    write: int
    radius: float


def priority(row):
    chain, score, _ = row
    sign = copysign(1., score)
    if isnan(score):
        # The raw diagnostic supplies one quiet NaN per sign.
        return sign, 0., sign, chain
    return 0, score, sign, chain


def wall(x):
    return 10. * max(abs(x) - 1., 0.)


def choose(case):
    n = len(case.rows)
    if (case.mode not in range(4) or not 1 <= case.write <= n <= 8 or
            sorted(case.order) != list(range(n)) or not 0 <= case.radius <= 8):
        raise ValueError("invalid ORDER01 schedule or ID permutation")
    ranked = []
    for i, (x, energy) in enumerate(case.rows):
        if (not isfinite(x) or (case.mode != RAW and not isfinite(energy)) or
                (case.mode >= FREE and bits(energy) != 0) or
                (case.mode == FREE and x not in (8., 9., 10., 11.))):
            raise ValueError("outside ORDER01 control domain")
        ranked.append((i, wall(x) if case.mode >= FREE else energy, x))
    if case.mode >= FREE and any(not isfinite(e) for _, e, _ in ranked):
        return "chain-failed"
    # Derive ranks from IDs, independently of the supplied arrival order.
    ranked.sort(key=priority)
    for flags in product((True, False), repeat=n):
        kept = [row for row, live in zip(ranked, flags) if live]
        if all(abs(Fraction(x) - Fraction(y)) >= Fraction(case.radius)
               for (_, _, x), (_, _, y) in combinations(kept, 2)):
            break
    if case.mode in (FIXED, FREE):
        # On 8..11 the first full step of -10 strictly satisfies Armijo.
        offset = 10. if case.mode == FREE else 0.
        kept = [(i, wall(x - offset), x - offset) for i, _, x in kept]
        if any(not isfinite(e) for _, e, _ in kept):
            return "shortlist-failed"
        kept.sort(key=priority)
    bound = kept[0][1] + 512.
    return [row for row in kept[:case.write] if row[1] <= bound]


def cases():
    zeros = ((0., 0.), (.5, -0.), (3., -0.), (4., 0.))
    free = tuple((x, 0.) for x in (11., 8., 10., 9.))
    fixed = ((0., 2.), (1., 1.), (3., -2.), (4., -2.))
    for order in permutations(range(4)):
        for radius, write in product((0., 1.), (1, 4)):
            yield Case(RAW, zeros, order, write, radius)
        yield Case(FIXED, fixed, order, 4, 0.)
        yield Case(FREE, free, order, 4, 0.)
        yield Case(FREE, free, order, 1, 2.)
        yield Case(CHAINS, ((2., 0.),) * 4, order, 4, 0.)
    tiny = 2.**-1074
    yield Case(RAW, tuple((float(i), e) for i, e in enumerate(
        (-0., -tiny, -2., 1., 0., tiny, -1., -2.))), tuple(reversed(range(8))), 8, 0.)
    # Isolate the effect of refinement from that of the first clustering.
    for radius in (0., 3.):
        yield Case(FREE, ((8., 0.), (10., 0.)), (1, 0), 1, radius)
    # Bare interface probes and genuine guards outside the finite theorem.
    for e in (inf, -inf, float("nan"), -float("nan")):
        yield Case(RAW, ((0., e), (1., 0.)), (1, 0), 2, 0.)
    yield Case(RAW, ((0., inf),), (0,), 1, 0.)
    for mode in (FIXED, CHAINS):
        yield Case(mode, ((sys.float_info.max, 0.),), (0,), 1, 0.)


def replay(program, pin, dest):
    requests, responses = [], []
    for c in cases():
        answer = choose(c)
        fields = [c.mode, c.write, bits(c.radius), len(c.rows)]
        for i in c.order:
            fields.extend([i, *map(bits, c.rows[i])])
        requests.append(line(fields))
        if isinstance(answer, str):
            responses.append(line([answer]))
        else:
            responses.append(line([len(answer)] + [w for i, e, x in answer for w in (i, bits(e), bits(x))]))
    request, expected = b"".join(requests), b"".join(responses)
    if sha256(program.read_bytes()).hexdigest() != pin:
        raise ValueError("wrong binary digest")
    dest.mkdir(mode=0o700)
    (dest / "request").write_bytes(request)
    (dest / "expected").write_bytes(expected)
    result = subprocess.run([program.resolve()], cwd=dest, capture_output=True,
                            input=request, timeout=60)
    (dest / "response").write_bytes(result.stdout)
    (dest / "stderr").write_bytes(result.stderr)
    (dest / "exit").write_text(f"{result.returncode}\n")
    if result.returncode or result.stderr or sha256(program.read_bytes()).hexdigest() != pin:
        raise ValueError("failed diagnostic or executable changed")
    if result.stdout != expected:
        pairs = zip_longest(responses, result.stdout.splitlines(True))
        i = next(i for i, (a, b) in enumerate(pairs) if a != b)
        raise ValueError(f"score ordering mismatch at case {i} (zero-based)")
    return dict(cases=len(requests), program=pin, request=sha256(request).hexdigest(),
                response=sha256(result.stdout).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("program", type=Path)
    cli.add_argument("pin")
    cli.add_argument("dest", type=Path)
    print(json.dumps(replay(**vars(cli.parse_args())), sort_keys=True))
