"""Signed radial table, raw arithmetic and decimal output in the absence of ring terms."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
from itertools import permutations
import math
import random
import subprocess

from bench import check_alignment, check_norm
from bench.check_alignment import floating, word


def cases():
    yield []
    contact = (1., 0., -0., 0., 0., 0.)
    for order in permutations((4096., -4096., 2.**-45)):
        yield [(*contact, a) for a in order]
    yield [(5e-324, 0., 0., 0., 0., 0., 0.1), (0.,)*6 + (-2.,)]
    yield [(1022., 0., 0., 0., 0., 0., 4096.)] * 255
    rng = random.Random(20481)
    for n in [1, 2, 7, 29, 129]:
        table = []
        for _ in range(n):
            p = tuple(rng.uniform(-200., 200.) for _ in range(3))
            t = tuple(x + rng.uniform(-2., 2.) for x in p)
            table.append((*p, *t, rng.uniform(-4096., 4096.)))
        yield table
        yield table[::-1]


def response(p, t, amplitude):
    r = sum((x-y)**2 for x, y in zip(p, t, strict=True)).sqrt()
    return amplitude / (1+(3*(1-r)).exp())


def verify(table, result):
    if len(table) > 255:
        raise ValueError("numerical probe accepts at most 255 rows")
    current = 0.
    exact = shown = magnitude = D(0)
    for row in table:
        if len(row) != 7:
            raise ValueError("expected two Cartesian points and one amplitude per row")
        p, t, a = row[:3], row[3:6], row[6]
        if (not all(math.isfinite(v) and abs(v) <= 16384 for v in row)
                or abs(a) > 4096
                or sum((Q(x)-Q(y))**2 for x, y in zip(p, t, strict=True)) > 1022**2):
            raise ValueError("row outside exact Cartesian alignment domain")
        u, v, w = [x-y for x, y in zip(p, t, strict=True)]
        radius = math.sqrt(u*u+v*v+w*w)
        current += a / (1. + math.exp(3.*(1.-radius)))
        x = tuple(map(D, p))
        target = tuple(map(D, t))
        exact += response(x, target, D(a))
        printed = [D(f"{value:.4f}") for value in p]
        shown += response(printed, target, D(a))
        magnitude += abs(D(a))
    actual = floating(int(result))
    if not math.isfinite(actual):
        raise ValueError("nonfinite table output")
    # Host exp can round differently from the executable's near-exp implementation.
    arithmetic = len(table)*(D(2)**-20 + D(2)**-31)
    raw = abs(D(actual)-exact)
    display = abs(D(f"{actual:.3f}")-shown)
    bound = arithmetic + D("0.0005") + D("0.75")*D(3).sqrt()*D("0.00005")*magnitude
    if raw > arithmetic or display > bound:
        raise ValueError("signed table exceeded error allowance")
    return raw, display, abs(D(current)-D(actual))


def request(table):
    return "table" + "".join(f" {word(x)}" for row in table for x in row) + "\n"


def _run(binary, requests):
    proc = subprocess.run([binary], input="".join(requests), text=True,
                          capture_output=True, check=True, timeout=40)
    return proc.stdout.splitlines()


def verify_accumulation(energies, answer):
    total = 0.
    budget = Q(0)
    for energy in energies:
        total += energy
        budget += abs(Q(energy)) + Q(1, 1 << 31)
    if budget > 1 << 20:
        raise ValueError("alignment reduction budget exceeded")
    if word(total) != int(answer):
        raise ValueError("alignment table differs from ordered addition of row energies")


def replay_rows(binary, data, answers):
    rows = [row for table in data for row in table]
    norms = _run(binary, (check_norm.request(row[:6]) for row in rows))
    inputs = []
    for row, norm in zip(rows, norms, strict=True):
        if not check_norm.inspect(row[:6], norm):
            raise ValueError("unverified Cartesian radius")
        inputs.append((floating(int(norm.split()[1])), row[6]))
    outputs = _run(binary, (f"align {word(r)} {word(a)}\n" for r, a in inputs))
    energies = []
    for (r, a), output in zip(inputs, outputs, strict=True):
        check_alignment.verify(r, a, output)
        energies.append(floating(int(output.split()[2])))
    offset = 0
    for table, answer in zip(data, answers, strict=True):
        verify_accumulation(energies[offset:offset+len(table)], answer)
        offset += len(table)


def check(binary):
    data = list(cases())
    answers = _run(binary, map(request, data))
    with localcontext() as ctx:
        ctx.prec = 100
        errors = [verify(row, ans) for row, ans in zip(data, answers, strict=True)]
    replay_rows(binary, data, answers)
    if len(set(answers[1:7])) < 2:
        raise ValueError("cancellation lost ordering sensitivity")
    for text in ("table 0\n", request([(0.,)*6+(math.inf,)]), request([(0.,)*7]*256),
                 request([(math.nan,)+(0.,)*6]), request([(0.,)*6+(4097.,)])):
        invalid = subprocess.run([binary], input=text, text=True, capture_output=True, timeout=10)
        if invalid.returncode != 2 or invalid.stdout:
            raise ValueError("invalid radial table accepted")
    return dict(tables=len(data), maxima=dict(zip(("raw", "display", "host_difference"),
                                                   map(float, map(max, zip(*errors))), strict=True)))
