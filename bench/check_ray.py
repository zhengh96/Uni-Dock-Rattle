"""Check every returned ray word and compare to exact coordinate geometry."""
from decimal import Decimal, localcontext
from fractions import Fraction
import math
import random
import subprocess

from bench import check_projection
from bench.check_alignment import floating, word


def norm2(axes):
    return sum(Fraction(x)**2 for x in axes)


def component_errors(radius, exact, axes):
    """Absolute signed-coordinate residuals in Å, evaluated without intermediate rounding."""
    return tuple(abs(Fraction(radius)*Fraction(u)-x)
                 for u, x in zip(axes, exact, strict=True))


def cases():
    # Two lost squares give a self-dot of 57/32 before short-ray rejection.
    a = 2.**-537
    yield a, .625*a, .625*a, 0., 0., 0.
    for x in (0., -0., 5e-324, 2.**-538, 2.**-537, 1e-6, 8., 16384.):
        for v in (math.nextafter(x, 0.), x, math.nextafter(x, math.inf)):
            if v <= 16384.:
                yield v, -0., 0., 0., 0., 0.
    yield 1., -1., 3., -2., -5., 3.
    yield 16384., -16384., 16384., -16384., 16384., -16384.
    rng = random.Random(80105)
    for _ in range(1024):
        start = [rng.uniform(-1024., 1024.) for _ in range(3)]
        yield (*start, *(x + rng.uniform(-4., 4.) for x in start))


def check(row, words):
    pairs = list(zip(row[:3], row[3:], strict=True))
    x, y, z = (a-b for a, b in pairs)
    sq = (x*x + y*y) + z*z
    radius = math.sqrt(sq)
    if len(words) != 9 or tuple(words[:5]) != tuple(map(word, (x, y, z, sq, radius))):
        raise ValueError("incorrect displacement, square or radius")
    residual, axis = check_projection.check((radius, 1., x, y, z), words[5:])
    exact = [Fraction(a)-Fraction(b) for a, b in pairs]
    q = sum(t*t for t in exact)
    if abs(Fraction(sq)-q) > q / 2**49 + Fraction(1, 2**95):
        raise ValueError("squared distance outside the error envelope")
    if q < 64 and (radius > 8 or (radius and max(map(abs, (x, y, z))) > 2*radius)):
        raise ValueError("interior ray outside the projection domain")
    if radius < 1e-6:
        return residual, axis, None
    axes = tuple(map(floating, words[6:]))
    if q < 64 and max(component_errors(radius, exact, axes)) > Fraction(radius) / 2**37:
        raise ValueError("guarded ray residual outside the component bound")
    if norm2(axes) > Fraction(3, 2):
        raise ValueError("unsuppressed ray exceeds the directional dot domain")
    with localcontext() as ctx:
        ctx.prec = 100
        norm = (Decimal(q.numerator)/Decimal(q.denominator)).sqrt()
        error = max(abs(Decimal(d) - Decimal(t.numerator)/Decimal(t.denominator)/norm)
                    for t, d in zip(exact, axes, strict=True))
        if error > Decimal(2)**-46:
            raise ValueError("normalization regression against exact-coordinate direction")
    return residual, axis, float(error)


def validate(executable, *, pass_fds=()):
    rows = list(cases())
    text = "".join("ray " + " ".join(str(word(x)) for x in row) + "\n" for row in rows)
    out = subprocess.run([executable], input=text, text=True, capture_output=True,
                         check=True, timeout=60, pass_fds=pass_fds)
    observed = [check(row, list(map(int, line.split())))
                for row, line in zip(rows, out.stdout.splitlines(), strict=True)]
    bad = ["", "0 " * 5, "0 " * 7, "0 0 0 0 0 x"]
    for i in range(6):
        for value in (math.nan, math.inf, -math.inf, math.nextafter(16384., math.inf),
                      math.nextafter(-16384., -math.inf)):
            fields = [0] * 6
            fields[i] = word(value)
            bad.append(" ".join(map(str, fields)))
    for line in bad:
        proc = subprocess.run([executable], input=f"ray {line}\n", text=True, capture_output=True,
                              timeout=10, pass_fds=pass_fds)
        if proc.returncode != 2 or proc.stdout:
            raise ValueError("invalid ray input accepted")
    return dict(cases=len(rows), rejected=len(bad), suppressed=sum(e is None for _, _, e in observed),
                max_residual=float(max(r for r, _, _ in observed)),
                max_axis=float(max(a for _, a, _ in observed)),
                max_normalization=max(e for _, _, e in observed if e is not None))
