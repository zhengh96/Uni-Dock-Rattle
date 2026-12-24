"""Exact rational audit of the experimental cosine comparator and height tail."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import factorial, inf, isfinite, nextafter, pi, ulp
from pathlib import Path
import struct
import subprocess
from typing import NamedTuple


class Case(NamedTuple):
    name: str
    points: tuple
    tau: float
    weight: float | None = None


class Step(NamedTuple):
    term: F
    residual: F
    omitted: F


class PathCheck(NamedTuple):
    w: F
    total: F
    path: list[Step]
    sign: int | None
    active: bool | None
    success: int | None


def scalar(w):
    """An exact k=1 guard boundary. Enter height directly with fixed total."""
    return Case(f"scalar-{w.hex()}", (), 2.**-32, w)


def roster():
    def simple(name, t, tau):
        return Case(name, ((0., 1., 0.), origin, (1., 0., 0.), (1., -1., t)), tau)

    origin = (0., 0., 0.)
    tiny = ulp(0.)
    tau = 2.**-21
    cases = [
        Case("odd-zero", ((-1., 1., 0.), origin, (1., 1., 1.), (2., 1., 1.)), .5),
        Case("even-zero", ((0., 0., 1.), origin, (1., 1., 0.), (2., 0., -1.)), 1.),
        simple("local", tau + 3*tau**3/8, tau),
        simple("delayed", 1.5*tau, tau),
        simple("subnormal", -2*tiny, tiny),
        simple("sign-cap", 1., pi/4),
        simple("height-cap", .75, .5),
        simple("large", 1., 2.**-40),
    ]
    for j in range(2, 41):
        for r in (1., 1.25, 1.5, 1.75):
            tau = r * 2.**-j
            cases.append(simple(f"scale-{j}-{r}", 1.5*tau, tau))
    for j in range(4, 54):
        for side in (-1, 1):
            cases.append(simple(f"near-{j}-{side}", .5463024898437905 + side*2.**-j, .5))
    w = 2.**-62
    return cases + [scalar(x) for x in (nextafter(w, 0.), w, nextafter(w, inf))]


def _dot(u, v):
    return sum(x*y for x, y in zip(u, v, strict=True))


def expectation(case):
    # Use the Gram identities rather than the two crosses and determinant.
    if case.weight is None:
        u, v, b = (tuple(F(t)-F(s) for t, s in zip(y, x, strict=True))
                   for x, y in zip(case.points[:-1], case.points[1:], strict=True))
        vv, uv, vb = _dot(v, v), _dot(u, v), _dot(v, b)
        x = uv*vb - _dot(u, b)*vv
        total = (_dot(u, u)*vv - uv*uv)*(_dot(b, b)*vv - vb*vb)
        w = total - x*x
        if x >= 0 or w <= 0:
            raise ValueError("outside the nonzero negative-axis comparison")
    else:
        w, total = F(case.weight), F(3)
    z = 2*F(case.tau)
    if not 0 < case.tau < pi/2 or not 0 < w < total:
        raise ValueError("invalid local frame")
    # Direct powers and factorials, independent of the host residual update.
    path = []
    tail = F(0)
    sign = active = success = None
    for k in range(1, 9):
        n = 2*k
        tail += (-1)**k * z**n / factorial(n)
        residual = factorial(n)*(2*w + total*tail)
        omitted = total*z**(n+2)
        path.append(Step(total*z**n, residual, omitted))
        if sign is None:
            if k % 2 and residual >= 0:
                sign, active = k, True
            elif k % 2 == 0 and residual <= 0:
                sign, active = k, False
                break
        if active and 2**64 * omitted < (n+1)*(n+2)*residual:
            success = k
            break
    return PathCheck(w, total, path, sign, active, success)


def validate_limb(line, tag, expected):
    name, base, top, *words = line.split()
    digits = list(map(int, words))
    if (name != tag or any(not -2**31 <= x < 2**31 for x in digits)
            or (digits and not digits[-1]) or int(top) != (digits[-1] if digits else 0)):
        raise ValueError(f"invalid {tag} digits")
    value = sum(x << (32*i) for i, x in enumerate(digits)) * F(2)**(32*int(base))
    if value != expected or (int(top) > 0)-(int(top) < 0) != (expected > 0)-(expected < 0):
        raise ValueError(f"incorrect {tag} value")


ANGLE = "6b185673a5fe7d2fce8766398ec30fbae14a54da367b56ca1a6249bff86eaefb"
FALLBACK = float.fromhex("0x1.23456789abcp-35")


def _word(x):
    return int.from_bytes(struct.pack(">d", x))


def _packet(case):
    if case.weight is None:
        mode = "frame"
        values = [case.tau, FALLBACK, *(x for p in case.points for x in p)]
    else:
        mode = "scalar"
        values = [case.tau, case.weight]
    return " ".join([case.name, mode, *(str(_word(x)) for x in values)]) + "\n"


def _line(lines, expected):
    actual = next(lines, "")
    if actual != expected:
        raise ValueError(f"expected {expected}, received {actual[:90]}")


def _return(lines, case, ref):
    tag, *result = next(lines, "").split()
    if tag != "observed":
        raise ValueError(f"unexpected {tag} instead of return")
    if ref.active is None:
        category, expected = "sign-cap", ["none"]
    elif ref.active is False:
        category, expected = "inactive", ["false", "0", str(_word(1.))]
    elif ref.success is None or case.name == "large":
        category = "height-cap" if ref.success is None else "asin-refusal"
        expected = ["true", str(_word(FALLBACK)), str(_word(1.))]
    else:
        # Check plumbing and signs only. Transcendental decoding is outside
        # the real polynomial budget and has a separate numerical study.
        category, expected = "decoded", None
        active, rise, unit = result
        value, = struct.unpack(">d", int(rise).to_bytes(8))
        if (active != "true" or not isfinite(value) or value <= 0. or value == FALLBACK
                or int(unit) not in (_word(1.), _word(2.**-480))):
            raise ValueError("bad decoded result")
    if expected is not None and result != expected:
        raise ValueError(f"wrong {category} return")
    if case.weight is None:
        _line(lines, "original " + " ".join(result))
    return category


def check_trace(cases, trace):
    rows = []
    lines = iter(trace.splitlines())
    for case in cases:
        ref = expectation(case)
        try:
            _line(lines, f"case {case.name}")
            if case.weight is None:
                for k in range(1, (ref.sign or 8)+1):
                    _line(lines, f"sign {k}")
                    validate_limb(next(lines, ""), "term", ref.path[k-1].term)
                    validate_limb(next(lines, ""), "bound", ref.path[k-1].residual)
            if ref.active:
                for k in range(ref.sign, (ref.success or 8)+1):
                    step = ref.path[k-1]
                    _line(lines, f"height {k} {ref.sign} {factorial(2*k)} {_word(case.tau)}")
                    raw = (2*k+1)*(2*k+2)*step.residual
                    for tag, value in (("w", ref.w), ("total", ref.total), ("square", (2*F(case.tau))**2),
                                       ("term", step.term), ("residual", step.residual),
                                       ("next", step.omitted), ("raw", raw), ("shifted", raw/2**64)):
                        validate_limb(next(lines, ""), tag, value)
                    if k == ref.success:
                        _line(lines, f"accept {k}")
            category = _return(lines, case, ref)
        except ValueError as exc:
            raise ValueError(f"{case.name}: {exc}") from exc
        rows.append(dict(case=case.name, sign=ref.sign, success=ref.success, outcome=category))
    if not rows or next(lines, None) is not None:
        raise ValueError("empty or surplus trace")
    return rows


def _replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"ambiguous observation site: {old}")
    return text.replace(old, new)


def _observe(source):
    source = source.replace("//!", "//")
    source = _replace(source, "if lower && bound.top()", '''
        println!("sign {k}");
        emit("term", &term);
        emit("bound", &bound);
        if lower && bound.top()''')
    source = _replace(source, "threshold.base -= 2;", '''
        println!("height {k} {first} {factorial} {}", tau.to_bits());
        emit("w", w);
        emit("total", total);
        emit("square", square);
        emit("term", &term);
        emit("residual", &residual);
        emit("next", &next);
        emit("raw", &threshold);
        threshold.base -= 2;
        emit("shifted", &threshold);''')
    return _replace(source, "let (a, i) = w.leading();",
                    'println!("accept {k}"); let (a, i) = w.leading();')


MUTATIONS = {
    "first": ("term, bound, k)", "term, bound, 1)", "local: expected height 3 3 720"),
    "polarity": ("if k%2 == 1 { 1 }", "if k%2 == 0 { 1 }", "odd-zero: incorrect residual value"),
    "factorial": ("factorial *= n*(n-1);", "factorial *= n*n;", "odd-zero: expected height 1 1 2"),
    "shift": ("threshold.base -= 2;", "threshold.base -= 1;", "odd-zero: incorrect shifted value"),
    "inclusive": ("&next, -1).top() > 0", "&next, -1).top() >= 0",
                  "scalar-0x1.0000000000000p-62: expected height 2 1 24"),
    "sign-only": ("if threshold.combine", "if k == first || threshold.combine",
                  "odd-zero: expected height 2 1 24"),
    "omitted": ("let next = term.mul(square);", "let next = term.scale(1);", "local: incorrect next value"),
    "cap": ("if k == 8 { break; }", "if k == 7 { break; }", "odd-zero: expected height 8 1"),
    "fallback": ("unwrap_or((fallback, 1.0))", "unwrap_or((0.0, 1.0))", "odd-zero: wrong height-cap return"),
}


def rejection(name, diagnostic):
    if not diagnostic.startswith(MUTATIONS[name][2]):
        raise ValueError(f"unrelated rejection for {name}: {diagnostic}")


def _run(folder, source, request):
    folder.mkdir()
    (folder/"observed.rs").write_text(source)
    for src in ("angle.rs", "probe.rs"):
        (folder/src).symlink_to(Path("..")/src)
    cmd = ["rustc", "--edition=2024", "--target=x86_64-unknown-linux-musl", "-C", "linker=rust-lld",
           "-C", "overflow-checks=yes", "probe.rs", "-o", "probe"]
    with (folder/"build.log").open("w") as log:
        subprocess.run(cmd, cwd=folder, stderr=log, check=True, timeout=60)
    with (folder/"run.log").open("w") as log:
        result = subprocess.run(["./probe"], cwd=folder, text=True, input=request,
                                stdout=subprocess.PIPE, stderr=log, check=True, timeout=30)
    (folder/"trace").write_text(result.stdout)
    return result.stdout


def examine(source, out, mutate):
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != ANGLE:
        raise ValueError("wrong angle.rs source digest")
    out.mkdir()
    (out/"angle.rs").write_bytes(raw)
    (out/"probe.rs").write_bytes(Path(__file__).with_name("tail_step_probe.rs").read_bytes())
    cases = roster()
    request = "".join(map(_packet, cases))
    (out/"request").write_text(request)
    observed = _observe(raw.decode())
    trace = _run(out/"base", observed, request)
    rows = check_trace(cases, trace)
    report = dict(angle=ANGLE, rows=rows, outcomes=Counter(row["outcome"] for row in rows),
                  trace=sha256(trace.encode()).hexdigest(), rejected={}, survived=[])
    if mutate:
        for name, (old, new, _) in MUTATIONS.items():
            edited = _replace(observed, old, new)
            altered = _run(out/name, edited, request)
            try:
                check_trace(cases, altered)
            except ValueError as exc:
                rejection(name, str(exc))
                report["rejected"][name] = str(exc)
            else:
                report["survived"].append(name)
    (out/"report.json").write_text(json.dumps(report, sort_keys=True)+"\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("angle", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mutate", action="store_true")
    args = parser.parse_args()
    report = examine(args.angle, args.output, args.mutate)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2))
    if report["survived"]:
        raise SystemExit("surviving variants")
