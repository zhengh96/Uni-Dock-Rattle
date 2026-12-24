"""Independent development readback for the three exposed 00e0758 sweeps."""
import argparse
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from hashlib import sha256
import json
from pathlib import Path
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def selftest():
    """Two identical rows at +pi/2. A length-two axis has alpha=1 and beta=2."""
    def word(x):
        return int.from_bytes(struct.pack(">d", x), "big")

    p = [-2,1,0, 0,0,0, 2,0,0, 6,0,1]
    # Unit offsets normal to the axis give dphi/dz_A=-1, dphi/dy_D=-1.
    # Translation and rotation then fix the two inner gradients.
    expected = [0,0,-1, 0,-2,2, 0,3,-1, 0,-1,0]
    row = dict(ids=list(range(4)), inputs=list(map(word, p)), kind=2, share=word(2),
               tolerance=word(0), skip=False)
    initial = list(range(16, 28))
    final = [x+y for x,y in zip(initial, expected, strict=True)]
    data = dict(n=4, xyz=row["inputs"], before=word(8), score=word(9), weight=word(.5),
                initial=list(map(word, initial)), final=list(map(word, final)),
                rows=[dict(row, ordinal=i) for i in range(2)])
    report = sweep(data, 110)
    require(report["field"] == expected and report["zero_changes"] == 6, "shared sites")
    require(report["unweighted"] == 2 and report["energy"] == 1, "weight")
    require(report["energy_error"] == report["max_error"] == 0, "exact result")
    # The rounded final score loses +1. Perturb one field component independently.
    data.update(before=word(2**53), score=word(2**53))
    data["final"][10] = word(final[10] + .25)
    report = sweep(data, 110)
    require(report["max_flat_index"] == 10 and report["max_error"] == D(".25"), "wrong axis")
    require(report["energy_error"] == 1, "swallowed increment")
    with localcontext() as ctx:
        ctx.prec = 110
        pi = get_pi()
        require(abs(pi-D("3.14159265358979323846264338327950288419716939937510")) < D("1e-50"), "pi")
        # At -3pi/4 the planar and threefold residuals have opposite signs.
        p[-2:] = [-1,-1]
        for kind, value, gain in ((0, "1", 4), (1, "1.5", 6)):
            e, rate, _ = term(list(map(D, p)), kind, D(2), D(0), pi)
            require(abs(e-D(value)) < D("1e-100") and abs(rate*pi-gain) < D("1e-100"), "ramp")
    print("hand cases passed")


MANIFEST = "9830fa9d551caff61a4fe701b2e495446502bd7c0bfffa547aad4fbe54629a99"
IMAGE = "72850d7899d5f9b7b2203aee6287122bdc4671a2fea404e826129736574a8c22"
ROSTERS = {
    "1G9V": (7, "25ed2b0e43d52e79de67ddc4b6c58080845193f32d792f36567c9b45a25eee0b"),
    "1S19": (8, "3631b62e6ea9f6605f1bb6f41a1f37237a1a1b0d59a34e764daa4ba6bd417801"),
    "2BSM": (17, "b20c77143b59529116aa9f13b79779d88f0ca9bcaf38fbeed7fa79d6ff10c2e2"),
}


def dec(bits):
    require(type(bits) is int and 0 <= bits < (1 << 64), "binary64 word")
    number = D.from_float(struct.unpack(">d", bits.to_bytes(8, "big"))[0])
    require(number.is_finite(), "nonfinite word")
    return number


def get_pi():
    """Gauss-Legendre iteration. This is a decimal check, not an enclosure."""
    a, b, t, p = D(1), D(1)/D(2).sqrt(), D(".25"), 1
    for _ in range(9):
        c = (a+b)/2
        t -= p*(a-c)**2
        b, a, p = (a*b).sqrt(), c, 2*p
    return (a+b)**2/(4*t)


def acute(t):
    require(0 <= t <= 1, "atan range")
    for _ in range(12):
        t /= 1+(1+t*t).sqrt()
    return 4096*sum((-1)**k*t**(2*k+1)/(2*k+1) for k in range(44))


def dot(a, b):
    return sum(x*y for x,y in zip(a, b, strict=True))


def cross(a, b):
    return [a[i]*b[j]-a[j]*b[i] for i,j in ((1,2),(2,0),(0,1))]


def term(xyz, kind, share, tau, pi):
    """Normal-based signed angle and closed four-site gradients in input order."""
    require(kind in (0, 1, 2) and min(share, tau) >= 0, "penalty parameters")
    u, v, w = ([xyz[k+i+3]-xyz[k+i] for i in range(3)] for k in (0,3,6))
    a, b = cross(u, v), cross(v, w)
    l, aa, bb = dot(v, v).sqrt(), dot(a, a), dot(b, b)
    require(min(l, aa, bb) > 0, "degenerate row")
    ja = [-l*d/aa for d in a]
    jd = [ l*d/bb for d in b]
    alpha, beta = dot(u, v)/dot(v, v), dot(w, v)/dot(v, v)
    jb = [-(1+alpha)*ja[i]+beta*jd[i] for i in range(3)]
    jc = [alpha*ja[i]-(1+beta)*jd[i] for i in range(3)]
    jac = ja+jb+jc+jd
    torques = [cross(xyz[k:k+3], jac[k:k+3]) for k in range(0,12,3)]
    require(max(abs(sum(r)) for r in zip(*torques)) < D("1e-90"), "rotation identity")
    require(max(abs(sum(jac[i::3])) for i in range(3)) < D("1e-90"), "translation identity")
    x, y = dot(a,b), dot(cross(a,b), v)/l
    require(x > 0 or y != 0, "principal cut")
    norm = (aa*bb).sqrt()
    if kind == 2:
        return share*(1-x/norm)/2, share*y/(2*norm), jac
    theta = 2*acute(abs(y)/(norm+abs(x)))
    if x < 0:
        theta = pi-theta
    phi = theta if y >= 0 else -theta
    half = pi/(2+kind)
    require(half > tau, "positive span")
    step = 2*half
    offset = phi-(phi/step).to_integral_value(rounding=ROUND_HALF_UP)*step
    span = half-tau
    rise = abs(offset)-tau if kind == 0 else span-abs(offset)
    # Decline uncertain comparisons. Never perturb a coordinate to choose a side.
    guard = D("1e-80")
    require(abs(rise) > guard and half-abs(offset) > guard, "unresolved edge")
    if rise < 0:
        return D(0), D(0), jac
    require(abs(offset) > guard, "unresolved center")
    sign = 1 if (offset > 0) == (kind == 0) else -1
    return share*rise/span, sign*share/span, jac


def sweep(data, precision):
    with localcontext() as ctx:
        ctx.prec = precision
        pi = get_pi()
        n, coords = data["n"], data["xyz"]
        require(len(coords) == len(data["initial"]) == len(data["final"]) == 3*n, "size")
        weight, total = dec(data["weight"]), D(0)
        field = [D(0)]*(3*n)
        touched = set()
        for i, row in enumerate(data["rows"]):
            sites = row["ids"]
            require(row["ordinal"] == i and row["skip"] is False, "row order or skip")
            require(len(set(sites)) == len(sites) == 4 and min(sites) >= 0 and max(sites) < n, "sites")
            idx = [3*site+axis for site in sites for axis in range(3)]
            require([coords[j] for j in idx] == row["inputs"], "site map")
            values = [dec(coords[j]) for j in idx]
            energy, rate, jac = term(values, row["kind"], dec(row["share"]), dec(row["tolerance"]), pi)
            total += energy
            for flat, component in zip(idx, jac, strict=True):
                field[flat] += weight*rate*component
                touched.add(flat)
        changes = [dec(y)-dec(x) for x,y in zip(data["initial"], data["final"], strict=True)]
        error = [abs(t-g) for t,g in zip(changes, field, strict=True)]
        peak = max(range(3*n), key=error.__getitem__)
        score = dec(data["score"])-dec(data["before"])
        return dict(coordinates=3*n, touched=len(touched), rows=len(data["rows"]),
                    zero_changes=changes.count(0), zero_touched=sum(changes[i] == 0 for i in touched),
                    unweighted=total, energy=weight*total, score_change=score,
                    energy_error=abs(weight*total-score), max_error=error[peak], max_flat_index=peak,
                    atom=peak//3, axis="xyz"[peak%3], field=field, changes=changes, errors=error)


def roster(folder, manifest, member, system):
    raw = manifest.read_bytes()
    require(sha256(raw).hexdigest() == MANIFEST, "manifest")
    prefix = f"{member}/{system}/"
    expected = {k[len(prefix):]: h for line in raw.decode().splitlines()
                for h, _, k in [line.partition("  ")] if k.startswith(prefix)}
    for key in ("dock", "roster.json", "gdb.log", "audit.json", "request", "gdb.exit", "ordinary", "response"):
        content = (folder/system/key).read_bytes()
        require(sha256(content).hexdigest() == expected[key], key)
        if key == "roster.json":
            result = json.loads(content)
        if key == "gdb.exit":
            require(content == b"0\n", "capture failed")
    require(expected["ordinary"] == expected["response"], "traced response")
    count, digest = ROSTERS[system]
    require(expected["dock"] == IMAGE and expected["roster.json"] == digest, "pinned capture")
    require(len(result["rows"]) == count, "incomplete rows")
    return result


def observe(folder, manifest, member, output):
    reports = {}
    for system in ROSTERS:
        data = roster(folder, manifest, member, system)
        coarse, high = (sweep(data, digits) for digits in (110, 155))
        for k in ("unweighted", "energy", "score_change", "energy_error", "max_error"):
            require(abs(coarse[k]-high[k]) < D("1e-90"), "precision drift")
        for k in ("field", "changes", "errors"):
            require(all(abs(x-y) < D("1e-90") for x,y in zip(coarse[k],high[k],strict=True)), k)
        require(high["max_flat_index"] == coarse["max_flat_index"], "unstable maximum")
        reports[system] = high
        print(system, "ncoord touched zero zero_touched peak site axis energy change error max_axis_error")
        print(high["coordinates"], high["touched"], high["zero_changes"], high["zero_touched"],
              high["max_flat_index"], high["atom"], high["axis"],
              *(format(high[k], ".14e") for k in ("energy","score_change","energy_error","max_error")))
    record = dict(systems=reports, manifest=MANIFEST, rosters=ROSTERS, image=IMAGE,
                  script=sha256(Path(__file__).read_bytes()).hexdigest(), precisions=[110,155])
    with output.open("x") as stream:
        json.dump(record, stream, sort_keys=True, default=str, allow_nan=False)
        stream.write("\n")
    print("sha256", sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--observe", nargs=4, metavar=("CASES", "MANIFEST", "MEMBER", "OUTPUT"))
    values = args.parse_args()
    selftest()
    if values.observe:
        cases, manifest, member, out = values.observe
        observe(Path(cases), Path(manifest), member, Path(out))
