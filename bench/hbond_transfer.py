"""RR-02-UDR-GAP. Compare the stored-input and rounded-gap derivatives."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import subprocess

from bench import check_hbond, check_search_gradient, check_search_pair, check_surface
from bench.cartesian_enumeration import Case, check_report
from bench.check_alignment import floating, word
from bench.contact_domain import RADII, evaluate
from bench.run import digest
from ud2.dms import Atom, Molecule


X = 3.8
Y = {"left": .3, "endpoint": math.nextafter(.3, -math.inf, steps=3),
     "right": math.nextafter(.3, -math.inf, steps=4), "ramp": .4, "off": .2, "saturated": 1.1}
LOWER = Q(-.7)
WEIGHT = -.767
GAP_ERROR = Q(1, 2**37)  # Surface.surface_error, in Å, subject to its domain
TERM_ERROR = Q(1, 2**41)  # Hbond.hbond_return at the supplied gap and direction
FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/hbond-gap-probes.json"
ARCHIVE_SHA256 = "03570d72c434db19f9cafc87be6600f4cb75ae3cc04685e9bdde8a076d732866"


def archive(path=FIXTURE):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("unexpected hydrogen-bond archive")
    return json.loads(raw)


def branch(gap, error=GAP_ERROR):
    """Certify the selected derivative branch for a closed gap interval."""
    d, e = Q(gap), Q(error)
    if e < 0:
        raise ValueError("negative gap uncertainty")
    if d + e <= LOWER:
        return "saturated"
    if d - e >= 0:
        return "off"
    if LOWER < d - e and d + e < 0:
        return "ramp"
    return "unresolved"


def _inputs(y):
    # Fixed RD3 fixture. X is the ligand's x component, y the receptor's.
    box = {f"{field}_{key}": value for key in "xyz" for field, value in (("center", 0), ("size", 8))}
    donor = Atom(7, (X, 0., 0.), 0., 5)
    acceptor = Atom(8, (y, 0., 0.), 0., 10)
    case = Case("gap", box, Molecule(0, 0, 1, "receptor", [acceptor]),
                Molecule(0, 0, 1, "ligand", [donor]), True, (True,), angular=False)
    rd3 = (f"RD3 -4 -4 -4 4 4 4 0\n1 0 0 0 0\n{y} 0 0 8 0 10 0 0\n"
           f"1\n1 0 0 0 0\n{X} 0 0 7 0 5 0 0\n0 0\n0\n")
    surface = (*donor.xyz, *acceptor.xyz, RADII[donor.kind], RADII[acceptor.kind])
    q, _, r = evaluate(surface[:6])
    if not X > y or q >= 64:
        raise ValueError("expected a positive axial displacement inside 8 Å")
    gap = r - (surface[6] + surface[7])
    # SEARCH weights, no charges, unit direction, one enabled bond.
    bond = (gap, WEIGHT, 1., 0., 0.)
    pair = (gap, -.0534, -.0034, .840245, -.0265, 0., WEIGHT, 1.,
            False, False, True, r, 0., 0., 0., 1., False)
    delta = (X-y, 0., 0.)
    inputs = dict(rd3=rd3, surface=check_surface.request(surface), hbond=check_hbond.request(bond),
                  search_gradient=check_search_gradient.request(pair, delta))
    return case, surface, bond, pair, delta, inputs


def _words(text, size):
    words = tuple(map(int, text.split()))
    if (len(words) != size or text != " ".join(map(str, words)) + "\n"
            or any(not 0 <= w < 2**64 or not math.isfinite(floating(w)) for w in words)):
        raise ValueError("malformed numeric response")
    return words


def _check(y, requests, output):
    case, surface, bond, pair, delta, inputs = _inputs(y)
    if inputs != requests or set(output) != set(inputs):
        raise ValueError("unexpected probe input or missing response")
    radius, gap = _words(output["surface"], 2)
    if (radius, gap) != (word(pair[11]), word(pair[0])):
        raise ValueError("surface did not supply the gradient arguments")
    check_surface.verify(surface, output["surface"])
    h = _words(output["hbond"], 6)
    check_hbond.check(bond, h)
    g = _words(output["search_gradient"], 40)
    check_search_pair.check(pair, g[:36])
    check_search_gradient.check_axes(pair, delta, floating(g[34]), g[36:])
    # The objective adds projected components to positive zero, including -0.
    energy, gx, gy, gz = check_report(case, output["rd3"])
    expected = [word(0. + floating(g[i])) for i in (33, 37, 38, 39)]
    if list(map(word, (energy, gx, gy, gz))) != expected:
        raise ValueError("Cartesian output disagrees with the isolated search kernel")

    exact = Q(X) - Q(y) - Q(surface[6]) - Q(surface[7])
    d = Q(pair[0])
    margin = branch(d)
    if abs(d - exact) > GAP_ERROR or margin not in ("unresolved", branch(exact, 0)):
        raise ValueError("invalid surface or branch enclosure")
    ideal_dr = Q(WEIGHT) / LOWER if LOWER < exact < 0 else Q(0)
    ideal_bond = Q(WEIGHT) * min(1, max(0, exact / LOWER))
    # The value is globally Lipschitz. The selected slope can jump at either knot.
    bound = TERM_ERROR + abs(Q(WEIGHT) / LOWER) * GAP_ERROR
    if abs(Q(floating(h[3])) - ideal_bond) > bound:
        raise ValueError("hydrogen-bond energy transfer failed")
    if margin != "unresolved" and abs(Q(floating(h[5])) - ideal_dr) > TERM_ERROR:
        raise ValueError("hydrogen-bond radial transfer failed within one branch")
    with localcontext() as ctx:
        ctx.prec = 100
        # The exact direction cosine dx/r is +1 in this axial geometry.
        ideal_gap = Decimal(exact.numerator) / exact.denominator
        e, dr, _ = check_search_pair.analytic((ideal_gap, *pair[1:]))
        return dict(exact_gap=str(exact), gap=pair[0], margin=margin,
                    ideal_bond=str(ideal_bond), ideal_bond_dr=str(ideal_dr),
                    bond_bound=str(bound), bond_dr_bound=None if margin == "unresolved" else str(TERM_ERROR),
                    bond=floating(h[3]), bond_dr=floating(h[5]),
                    energy=energy, radial=floating(g[34]), gx=gx,
                    ideal_energy=float(e), ideal_gx=float(dr),
                    energy_error=float(Decimal(energy)-e), gx_error=float(Decimal(gx)-dr))


def replay(data):
    if set(data["requests"]) != set(Y) or set(data["responses"]) != set(Y):
        raise ValueError("incomplete case roster")
    return {k: _check(y, data["requests"][k], data["responses"][k]) for k, y in Y.items()}


def collect(folder):
    """Reproduce the historical capture only with the archived probe pair."""
    probes = {name: folder / name for name in ("enum_probe", "numeric_probe")}
    hashes = {name: digest(path) for name, path in probes.items()}
    if hashes != archive()["binary"]:
        raise ValueError("probe differs from archived binary")
    for name, path in probes.items():
        if digest(path.with_suffix(".verdict")) != hashes[name]:
            raise ValueError(f"verdict differs from {name}")
    inputs = {k: _inputs(y)[-1] for k, y in Y.items()}
    outputs = {}
    for case, batch in inputs.items():
        outputs[case] = {}
        for operation, request in batch.items():
            binary = probes["enum_probe" if operation == "rd3" else "numeric_probe"]
            result = subprocess.run([binary], input=request.encode("ascii"), capture_output=True,
                                    timeout=15, check=True)
            outputs[case][operation] = result.stdout.decode("ascii")
    if hashes != {name: digest(path) for name, path in probes.items()}:
        raise ValueError("probe changed during collection")
    return dict(binary=hashes, requests=inputs, responses=outputs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, help="directory with the probes and their verdicts")
    args = parser.parse_args(argv)
    frozen = archive()
    data = collect(args.native.resolve()) if args.native else frozen
    if data != frozen:
        raise ValueError("native replay differs from the archived requests or responses")
    report = dict(binary=data["binary"], cases=replay(data), archive_sha256=ARCHIVE_SHA256)
    if args.native:
        report["matches_archive"] = True
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
