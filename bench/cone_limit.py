"""RR-15 non-blind, synthetic RD3 diagnostic. Extremely short D-X bonds are
not physical. The probe observes final energies and gradients, not local
direction arguments. Infer the latter with an isolated X control.
"""
import argparse
from dataclasses import dataclass
from decimal import Decimal as D, localcontext
import json
import math
from pathlib import Path

from bench.cartesian_enumeration import Case, run_probe
from ud2.dms import Atom, Molecule

LENGTHS = (5e-7, math.nextafter(1e-6, 0.), 1e-6, math.nextafter(1e-6, math.inf), 2e-6, 1.4)


def case(length, control):
    pocket = {f"{key}_{a}": value for a in "xyz" for key, value in (("center", 0.), ("size", 8.))}
    rec = Molecule(0, 0, 1, "A", atoms=[Atom(8, (-.35, .95, 0.), 0., 10)])
    atoms = [Atom(6, (length, 0., 0.), 0., 3)]
    if not control:
        atoms.insert(0, Atom(8, (0., 0., 0.), 0., 9))
    lig = Molecule(0, 0, len(atoms), "X" if control else "DX", atoms=atoms,
                   bonds=[] if control else [(0, 1, 1)])
    return Case(f"cone-{length}-{lig.size}", pocket, rec, lig, True, (True,) * lig.size)


@dataclass(frozen=True)
class Reference:
    energy: float
    carbon_energy: float
    weight: float
    angular: float
    dy: float
    xy: float
    carbon_y: float
    donor: float
    attached: float
    raw_radial_y: float


def reference(length):
    """Construct the optimal planar H explicitly and differentiate scalar
    energies along y. At the length guard this tests only the transverse
    path, which stays on the active side, not a full derivative.
    """
    with localcontext() as ctx:
        ctx.prec = 90
        ax, ay, span, cb = map(D, (-.35, .95, .76604444, -.33380686))
        sb = (1-cb*cb).sqrt()
        x, h = D(length), D("1e-25")

        def radial(dx, dy, radius):
            gap = (dx*dx+dy*dy).sqrt() - D(radius) - D(1.7)
            # D-A is in the saturated H-bond region. X has no H-bond term.
            if gap >= D(-.7):
                raise ValueError("outside the contact plateau")
            return (D(-.0534)*(-4*gap*gap).exp() + D(-.0034)*(-((gap-3)**2)/4).exp()
                    + D(.840245)*gap*gap)

        def scalar(dy, xy):
            length_dx = (x*x+(xy-dy)**2).sqrt()
            w = D(0)
            if length_dx >= D(1e-6):
                # A lies counterclockwise of D-X. Rotate that unit ray by
                # beta to place the optimal H one angstrom from D.
                hx = (cb*x-sb*(xy-dy))/length_dx
                hy = (sb*x+cb*(xy-dy))/length_dx
                u, v = ax-hx, ay-dy-hy
                w = (hx*u+hy*v)/(span*(u*u+v*v).sqrt())
                if not 0 < w < 1:
                    raise ValueError("outside the active cone ramp")
            base = radial(ax, ay-dy, 1.7)
            donor = base + D(-.767)*w
            carbon = radial(ax-x, ay-xy, 1.9)
            if min(donor, carbon) <= 0:
                raise ValueError("expected positive pair energies")
            cap = 10/(10+donor)
            isolated = 10*carbon/(10+carbon)
            return donor*cap+isolated, isolated, w, D(-.767)*cap*cap, base

        def diff(a, b):
            return [(z-t)/(2*h) for z, t in zip(scalar(a, b), scalar(-a, -b), strict=True)]

        d, attached = diff(h, 0), diff(0, h)
        return Reference(*map(float, (*scalar(0, 0)[:4], d[0], attached[0], attached[1],
                                      d[2], attached[2], d[4])))


def check(length, full, carbon):
    ref = reference(length)
    energy, dy, xy = full
    ex, gx = carbon
    # Invert the positive cap E=10e/(10+e) to recover its slope.
    scale = (1.-(energy-ex)/10.)**2
    angular = -.767*scale
    if not angular:
        raise ValueError("singular angular coefficient")
    donor = (dy-scale*ref.raw_radial_y)/angular
    attached = (xy-gx)/angular
    observed = (energy, dy, xy, ex, gx, angular, donor, attached)
    expected = (ref.energy, ref.dy, ref.xy, ref.carbon_energy, ref.carbon_y,
                ref.angular, ref.donor, ref.attached)
    if not all(math.isclose(a, b, rel_tol=2e-11, abs_tol=2e-11)
               for a, b in zip(observed, expected, strict=True)):
        raise ValueError(f"cone discrepancy at {length}: {observed} vs {expected}")
    return dict(length=length, energy=energy, donor_y=dy, attached_y=xy,
                carbon_energy=ex, carbon_y=gx, inferred_angular=angular,
                inferred_weight_dy=donor, inferred_weight_xy=attached,
                outside_derivative_bound=max(abs(donor), abs(attached)) > 2**24)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("enum_probe", type=Path)
    program = parser.parse_args().enum_probe
    for length in LENGTHS:
        full = run_probe(program, case(length, False))
        isolated = run_probe(program, case(length, True))
        print(json.dumps(check(length, (full[0], full[2], full[5]), (isolated[0], isolated[2])),
                         allow_nan=False))
