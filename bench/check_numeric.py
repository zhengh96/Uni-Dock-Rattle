"""Compare raw binary64 outputs to the operation sequence and to exact rationals."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as Q
import json
import math
from pathlib import Path
import random
import struct
import subprocess

from bench.run import digest, save
from bench.near64 import verify_exp
from bench import check_bins, check_charge_product, check_contact_join, check_electrostatic
from bench import check_interaction, check_surface, check_table
from bench import check_dot3, check_explicit_angle, check_internal_gradient, check_ray
from bench import check_gradient_update, check_search_gradient, check_search_pair
from bench import check_cavity, check_clusters, check_joint, contact_domain
from bench import check_hbond, check_hydrophobic, check_projection, check_repulsion
from bench import check_alignment, check_norm, check_pruning, check_radius, check_reduction, check_rmsd, check_switch


def bits(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def number(x):
    return struct.unpack(">d", struct.pack(">Q", x))[0]


def cases():
    for value in (-16384., -8., -1., -0.0, 0., 1., 1.0000005, 8., 16384.):
        for adj in (math.nextafter(value, -math.inf), value, math.nextafter(value, math.inf)):
            if abs(adj) > 16384:
                continue
            for energy in (-128., -1., -5e-324, -0., 0., 5e-324, 1e-300, 1e-16,
                           0.1, 1., 10., 128.):
                yield adj, -value, value, 0., -adj, value, energy, value, -adj
    rng = random.Random(196883)
    for _ in range(4096):
        coords = [rng.uniform(-16384., 16384.) for _ in range(6)]
        yield *coords, rng.uniform(-128., 128.), rng.uniform(-16384., 16384.), rng.uniform(-16384., 16384.)


def staged(row):
    a,b,c,u,v,w,e,r,t = row
    x,y,z = a-u, b-v, c-w
    scale = x * 1e6
    if e > 0:
        f = 10. / (10. + e)
        e,r,t = e*f, r*(f*f), t*(f*f)
    return (x,y,z,x*x+y*y+z*z,scale,scale+0.5,e,r,t)


def decisions(row):
    a,b,c,u,v,w,e,r,t = row
    h,f,rho,s,z,p,q = a/4,b/4,c/4,u/1024,v/1024,w/4,t/4
    entry = h + f*s*z - rho*(s*q + z*p)
    H,F,R,S,Z,P,QZ = map(Q, (h,f,rho,s,z,p,q))
    exact = H + F*S*Z - R*(S*QZ + Z*P)
    flags = (t < r and t <= r + 0.0001*e, t <= r or b < 0, t < min(r,a))
    return (bits(entry), *map(int, flags)), abs(Q(entry) - exact)


def deviations(row, output):
    a,b,c,u,v,w,e,r,t = map(Q, row)
    d2, tick, energy, radial, angular = map(Q, (output[3], *output[5:]))
    f = 10 / (10 + max(e, Q(0)))
    return (abs(d2 - ((a-u)**2 + (b-v)**2 + (c-w)**2)),
            abs(tick - ((a-u)*10**6 + Q(1,2))),
            abs(energy - e*f), abs(radial - r*f**2), abs(angular - t*f**2))


def gaussian(row, words):
    d, a, b = row[0]*(3./8192), row[1]/16384., row[2]/16384.
    return gaussian_result(d, a, b, words)


def gaussian_result(d, a, b, words):
    z = d - 3.
    p, q, x, y, left, right, energy, slope = map(number, words)
    if not (0 < x <= 1. and 0 < y <= 1.):
        raise ValueError("an exponential left the allowed interval")
    expected = (-4.*d*d, -0.25*z*z, a*x, b*y, a*x+b*y, -8.*d*(a*x)-0.5*z*(b*y))
    if (*words[:2], *words[4:]) != tuple(map(bits, expected)):
        raise ValueError("Gaussian arithmetic order mismatch")
    D, A, B, X, Y = map(Q, (d,a,b,x,y))
    Z = D - 3
    errors = (abs(Q(p) + 4*D*D), abs(Q(q) + Z*Z/4),
              abs(Q(energy) - (A*X+B*Y)), abs(Q(slope) + 8*D*A*X + Z*B*Y/2))
    with localcontext() as ctx:
        ctx.prec = 100
        ulps = max(abs(Q(Decimal(t).exp()) - Q(e))/Q(math.ulp(e)) for t,e in ((p,x),(q,y)))
        delta = Decimal(d)
        far = delta - 3
        g1 = Decimal(a) * (-4*delta*delta).exp()
        g2 = Decimal(b) * (-far*far/4).exp()
        full = (abs(Decimal(energy) - (g1 + g2)),
                abs(Decimal(slope) - (-8*delta*g1 - far*g2/2)))
    verify_exp(p, x)
    verify_exp(q, y)
    if full[0] > Decimal(2) ** -39 or full[1] > Decimal(2) ** -35:
        raise ValueError(f"composed Gaussian error outside the bound for {d,a,b}")
    return errors, tuple(map(float, (ulps, *full)))


def check(executable):
    from bench.check_pair_total import validate as validate_pair
    rows = list(cases())
    payload = "".join(" ".join(str(bits(x)) for x in row) + "\n" for row in rows)
    result = subprocess.run([executable], input=payload, text=True, capture_output=True, check=True, timeout=90)
    names = ("distance_squared", "tick", "energy", "radial", "angular", "bfgs_entry",
             "first_exponent", "second_exponent", "gaussian_sum", "gaussian_rate")
    bounds = tuple(Q(1, 1 << k) for k in (17,16,40,33,33,19,42,42,48,41))
    maxima = [Q(0)] * len(names)
    observed = [0.] * 3
    alternative = 0
    outcomes = set()
    for row, response in zip(rows, result.stdout.splitlines(), strict=True):
        output = staged(row)
        control, update_error = decisions(row)
        outcomes.add(control[1:])
        words = tuple(map(int, response.split()))
        if words[:13] != (*map(bits, output), *control):
            raise ValueError(f"IEEE disagreement for {row} at {response}")
        extra, composed = gaussian(row, words[13:])
        observed = list(map(max, observed, composed))
        error = (*deviations(row, output), update_error, *extra)
        for i, (x, bound) in enumerate(zip(error, bounds, strict=True)):
            if x > bound:
                raise ValueError(f"{names[i]} violated absolute error bound for {row}")
            maxima[i] = max(maxima[i], x)
        e,r,t = row[-3:]
        den = 1 + max(e, 0.) / 10
        if (e / den, r / (den*den), t / (den*den)) != output[-3:]:
            alternative += 1
    if not alternative:
        raise ValueError("cases do not detect a change of arithmetic order")
    if any({flags[i] for flags in outcomes} != {0, 1} for i in range(3)):
        raise ValueError("missing a decision branch")
    for malformed in ("0 1", "0 " * 10, "0 " * 8 + str(bits(math.nan)), "0 " * 8 + str(2**64)):
        bad = subprocess.run([executable], input=malformed+"\n", text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError("invalid row did not fail cleanly")
    return dict(executable=digest(executable), cases=len(rows), different_order=alternative,
                alignment=check_alignment.check(executable),
                norm=check_norm.check(executable),
                table=check_table.check(executable),
                joint=check_joint.check(executable),
                cavity=check_cavity.check(executable),
                contact_radius=contact_domain.check(executable),
                surface=check_surface.check(executable),
                bins=check_bins.check(executable),
                hbond=check_hbond.validate(executable),
                hydrophobic=check_hydrophobic.validate(executable),
                repulsion=check_repulsion.validate(executable),
                charge_product=check_charge_product.validate(executable),
                electrostatic=check_electrostatic.validate(executable),
                contacts=check_contact_join.validate(executable),
                interaction=check_interaction.validate(executable),
                search_pair=check_search_pair.validate(executable),
                search_gradient=check_search_gradient.validate(executable),
                gradient_update=check_gradient_update.validate(executable),
                internal_gradient=check_internal_gradient.validate(executable),
                projection=check_projection.validate(executable),
                gaussian_repulsion=validate_pair(executable),
                radius=check_radius.check(executable),
                reduction=check_reduction.check(executable),
                pruning=check_pruning.check(executable),
                rmsd=check_rmsd.check(executable),
                clusters=check_clusters.check(executable),
                switches=check_switch.check(executable),
                direction_ray=check_ray.validate(executable),
                direction=check_dot3.validate(executable),
                explicit_angle=check_explicit_angle.validate(executable),
                decision_tuples=sorted(outcomes),
                decimal_probe=dict(zip(("exp_ulps", "energy_abs", "slope_abs"), observed, strict=True)),
                max_abs=dict(zip(names, map(float, maxima), strict=True)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("executable", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    result = check(args.executable.resolve(strict=True))
    save(result, args.report)
    print(json.dumps(result))
