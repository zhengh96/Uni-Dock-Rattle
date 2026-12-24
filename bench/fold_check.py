"""Exposed UDR-FOLD01 controls. Unit share, radians, binary64 input words."""
import argparse
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path


CUT = "a6edcb26f71b9614f7e66a5c38f99a24836d87384839b262b82530b0efa6435b"
IMAGE = "c4538b9cff0084bcdde5fb847ca65675fd1318a7e310478f8d570298b51aa0f0"
D = 2.**-52
P = math.pi
METHODS = ("original", "center", "split")


def atan_bounds(x):
    """Adjacent partial sums enclose atan on this interval by alternation."""
    if not 0 <= x <= Q(1, 5):
        raise ValueError("arctangent argument outside study")
    power, total, odd = x, Q(0), 1
    while True:
        term = power / odd
        if abs(term) < Q(1, 2**190):
            return tuple(sorted((total, total + term)))
        total += term
        power *= -x*x
        odd += 2


def pi_bounds():
    # Machin's identity. Subtraction reverses the bounds on the second term.
    a, b = atan_bounds(Q(1, 5))
    c, d = atan_bounds(Q(1, 239))
    return 16*a - 4*d, 16*b - 4*c


def rounded(lo, hi):
    if lo > hi or float(lo) != float(hi):
        raise ValueError("reference rounding unresolved")
    return float(lo)


PI = pi_bounds()
TAIL = rounded(PI[0] - Q(P), PI[1] - Q(P))


def sign(x):
    return int(x > 0) - int(x < 0)


def offset(phi):
    """Signed distance from the real cut. Positive on its +π approach."""
    return tuple(sorted(sign(phi)*(p - abs(Q(phi))) for p in PI))


def guard(phi, error, tol):
    """Piecewise rate sign for an entire circular error ball, or None if unresolved."""
    if (not P - 1 <= abs(phi) <= math.nextafter(P, math.inf)
            or not math.isfinite(error) or error < 0 or not 0 <= tol < P/2):
        raise ValueError("invalid cut interval")
    a, b = offset(phi)
    lo, hi = a - Q(error), b + Q(error)
    if lo < -1 or hi > 1:
        return None
    if lo > Q(tol):
        return -1
    if hi < -Q(tol):
        return 1
    if -Q(tol) <= lo <= hi <= Q(tol):
        return 0
    return None


def width(kind, tol):
    if kind not in (0, 1) or not 0 <= tol < P/(2 + kind):
        raise ValueError("invalid profile or tolerance")
    return P/(2 + kind) - tol


def ideal(kind, interval, tol):
    """Real energy and selected angular rate rounded only at the end."""
    width(kind, tol)
    a, b = interval
    if a > b or max(abs(a), abs(b)) > 1:
        raise ValueError("outside the common cut neighborhood")
    tau = Q(tol)
    if -tau <= a <= b <= tau:
        return 0., 0.
    if not (b < -tau or tau < a):
        raise ValueError("unresolved cut or tolerance crossing")
    lo, hi = sorted((abs(a), abs(b)))
    wlo, whi = (p/(kind + 2) - tau for p in PI)
    energy = rounded((lo - tau)/whi, (hi - tau)/wlo)
    return energy, -sign(a)*rounded(1/whi, 1/wlo)


def model(method, kind, phi, tol):
    """The original Rust fold and two local alternatives, each at unit share."""
    if not P - 1 <= abs(phi) <= math.nextafter(P, math.inf):
        raise ValueError("angle outside study")
    w = width(kind, tol)
    if method == "original":
        period = P if kind == 0 else 2*P/3
        ratio = abs(phi)/period
        integer = math.floor(ratio)
        # Rust rounds ties away from zero. Avoid adding 0.5 before flooring.
        nearest = integer + int(ratio - integer >= 0.5)
        x = phi - period*(sign(phi)*nearest)
        height = abs(x) - tol if kind == 0 else w - abs(x)
        direction = sign(x) if kind == 0 else -sign(x)
        if not 0 < abs(x) < period/2:
            direction = 0
    elif method in ("center", "split"):
        delta = P - abs(phi)
        if method == "split":
            delta += TAIL
        height = abs(delta) - tol
        direction = -sign(phi)*sign(delta)
    else:
        raise ValueError("unknown fold")
    if height <= 0:
        return 0., 0.
    if height >= w:
        return 1., 0.
    return height/w, direction/w


def geometry(d, s, t):
    """CUT01 transverse rays, exact on the stored coordinates."""
    a, z = 1. + d, s*(-1. + t)
    x, y = -Q(a) + s*Q(z), Q(a)*Q(z) + s
    dz = -1/(1 + Q(z)**2)
    lo, hi = atan_bounds(abs(y)/(-x))
    interval = tuple(sorted((sign(y)*lo, sign(y)*hi)))
    rx, ry = -a + s*z, a*z + s
    return dict(exact=(x, y, dz), offset=interval, rounded=[rx.hex(), ry.hex()],
                phi=math.atan2(ry, rx))


def compare(seen, want):
    if sign(seen) == sign(want):
        return "same"
    if seen == 0:
        return "missing"
    return "spurious" if want == 0 else "reversed"


def comparison(seen, want):
    return dict(value=seen, sign=compare(seen[1], want[1]),
                error=[abs(x-y) for x, y in zip(seen, want, strict=True)])


def words():
    for kind in (0, 1):
        for s in (-1, 1):
            u = math.ulp(P)
            for x in (P + u, P, P - u, P - 2*u, P - 2.**-20, P - .25):
                phi = s*x
                interval = offset(phi)
                tolerances = {0., math.nextafter(P/(kind + 2), 0.)}
                for distance in (abs(P-x), abs(rounded(*interval))):
                    tolerances.update((math.nextafter(distance, 0.), distance,
                                       math.nextafter(distance, math.inf)))
                for tol in sorted(tolerances):
                    want = ideal(kind, interval, tol)
                    yield dict(kind=kind, phi=phi.hex(), tol=tol.hex(), reference=want,
                               models={m: comparison(model(m, kind, phi, tol), want)
                                       for m in METHODS})


def replay(row, params):
    d, s, t, kind = params
    g = geometry(d, s, t)
    x, y, dz = g["exact"]
    phi = g["phi"]
    observed = row["observed"]
    if ((row["d"], row["s"], row["t"], row["kind"]) != params
            or row["exact"] != list(map(str, g["exact"])) or row["reconstructed"] != g["rounded"]
            or len(observed) != 13 or not all(map(math.isfinite, observed))):
        raise ValueError("wrong CUT01 geometry or field")

    def weighted(pair):
        return .5*pair[0], .5*pair[1]*float(dz)

    if kind == 2:
        # Smooth control only. No rational enclosure claim for this path.
        norm = math.hypot(float(x), float(y))
        want = weighted(((1 - float(x)/norm)/2, float(y)/(2*norm)))
        models = {"original": weighted(((1 - math.cos(phi))/2, math.sin(phi)/2))}
    else:
        want = weighted(ideal(kind, g["offset"], 0.))
        models = {m: weighted(model(m, kind, phi, 0.)) for m in METHODS}
    if max(abs(want[0] - row["energy"]), abs(want[1] - row["gradient"])) > 1e-12:
        raise ValueError("inconsistent CUT01 reference")
    native = (observed[0], observed[12])
    # A posteriori only. The sign test itself takes no geometric side label.
    lo, hi = offset(phi)
    a, b = g["offset"]
    bound = max(abs(lo - b), abs(hi - a))
    error = float(bound)
    if Q(error) < bound:
        error = math.nextafter(error, math.inf)
    return dict(kind=kind, d=d, s=s, t=t, phi=phi.hex(), y=str(y), reference=want,
                angular_error_bound=error, guard=guard(phi, error, 0.) if kind < 2 else None,
                native=comparison(native, want), reconstruction=comparison(models["original"], native),
                models={k: comparison(v, want) for k, v in models.items()})


def study(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != CUT:
        raise ValueError("wrong CUT01 summary digest")
    data = json.loads(raw)
    if data["image"] != IMAGE:
        raise ValueError("wrong observer")
    cases = [(d, s, t, kind) for s in (1, -1)
             for d, t in ((D, 0.), (D, D/2), (D, 2*D), (D, 2.**-20), (0., 0.))
             for kind in range(3)]
    panel = [replay(row, params) for row, params in zip(data["rows"], cases, strict=True)]
    return dict(summary=CUT, image=IMAGE, trajectory=panel, words=list(words()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = study(args.summary)
    blob = (json.dumps(report, sort_keys=True, allow_nan=False) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(blob)
    print(sha256(blob).hexdigest())
