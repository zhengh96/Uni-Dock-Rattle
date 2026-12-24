"""Generate an isolated search-only projection experiment on the pinned CPU source."""
import argparse
from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
import struct


PINS = {
    "minimize.rs": "8209c28c7dd2857eb2eb5519f7f13621d6a98b5063a28d539db2f45d004a7471",
    "search.rs": "6e17c5d835acdddc0ee1e4c7d2e90ddb3022ac5a25c2b7d9f25bf29429d886b4",
    "pose.rs": "7f2ef31fd500bdf52e201e83483a4ea0ca0e0c58123f9ed56f097685559304aa",
}
ARMS = ("control", "defer", "poison")


def once(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f"ambiguous overlay site {old}")
    return code.replace(old, new)


# The private copy keeps the ordinary solver intact. Derive a second entry
# from its body so scale selection, norm checks and BFGS updates stay identical.
def _step(code):
    body = code[code.index("    pub fn projected"):]
    for old, new in (
        ("pub fn projected", "pub(crate) fn search_step"),
        ("&mut [f64]) -> Option<f64>", "&mut [f64], Option<(f64, f64)>) -> Option<f64>"),
        ("evaluate(x, &mut self.g)?", "evaluate(x, &mut self.g, None)?"),
        ("evaluate(&self.trial, &mut self.trial_g)",
         "evaluate(&self.trial, &mut self.trial_g, Some((e, predicted)))"),
    ):
        body = once(body, old, new)
    return code + "\nimpl Workspace {\n" + body


PENALTY = """
impl Pose {
    // Some is a validated energy rejection. None requires the ordinary projection.
    pub(crate) fn rejected(&self, torsions: &[Torsion], energy: f64, current: f64,
                           predicted: f64) -> Option<f64> {
        if !self.plan.direct || self.angles.len() != torsions.len() { return None; }
        let mut penalty = 0.0;
        for (j, t) in torsions.iter().enumerate() {
            let d = displacement(self.angles[j], &t.ranges);
            penalty += 5.0 * d * d;
        }
        let next = energy + penalty;
        if !next.is_finite() || crate::armijo(current, next, predicted) { return None; }
        if !self.plan.matches(torsions) { return None; }
        for t in torsions {
            axis(t, &self.xyz)?;
        }
        Some(next)
    }
}
"""


def _trial(code, poison, audit):
    local = code[code.index("    pub fn optimize("):code.index("\n}\n\nimpl Search")]
    trial = """            if let Some((current, predicted)) = gate {
                if let Some(next) = self.trial.rejected(rotations, e, current, predicted) {
"""
    if poison:
        trial += '                    grad.fill(f64::NAN);\n'
    if audit:
        trial += '                    eprintln!("@defer");\n'
    trial += """                    return Some(next);
                }
            }
"""
    local = once(local, "pub fn optimize(", "fn search_trial(")
    local = once(local, "self.work.minimize(&mut self.step, n, 1e-5, |u, grad|",
                 "self.work.search_step(&mut self.step, n, 1e-5, f64::INFINITY, |u, grad, gate|")
    local = once(local, "        })?;", "        }, |_,_,_| true)?;")
    site = "            let penalty = self.trial.project("
    local = once(local, site, trial + site)
    for pose in ("current", "trial"):
        call = f"local.optimize(self, rot, &mut {pose}, cfg.fixed, cfg.local_steps)"
        code = once(code, call, call.replace("local.optimize", "local.search_trial"))
    return code + "\nimpl Local {\n" + local + "\n}\n"


def _audit(minimizer, search, pose):
    # All continuous quantities in the paired tape are unsigned IEEE words.
    def before(code, anchor, line):
        return once(code, anchor, line + "\n" + anchor)

    minimizer = before(minimizer, "        if !e.is_finite()",
        '        eprintln!("I {} {} {:?}", e.to_bits(), gg.to_bits(), words(&self.g));')
    minimizer = before(minimizer, "                if feasible && predicted",
        '                eprintln!("T {} {} {} {:?}", alpha.to_bits(), predicted.to_bits(), feasible, words(&self.trial));')
    minimizer = before(minimizer, "                        if next.is_finite()",
        '                        eprintln!("R {} {}", next.to_bits(), next.is_finite() && crate::armijo(e, next, predicted));')
    minimizer = before(minimizer, "                            if norm2.is_finite()",
        '                            eprintln!("N {} {:?}", norm2.to_bits(), words(&self.trial_g));')
    minimizer = before(minimizer, "#[inline]\nfn product(",
        'fn words(x: &[f64]) -> Vec<u64> { x.iter().map(|v| v.to_bits()).collect() }')
    search = before(search, "        self.step.fill(0.0);",
        '        eprintln!("B {} {} {}", rotations.len(), fixed, n);')
    search = before(search, "            let penalty = self.trial.project(",
        '            eprintln!("C {} {:?} {:?}", e.to_bits(), pose_bits(&self.trial), point_bits(&self.g));')
    search = before(search, "        Some(min)",
        '        eprintln!("S {} {} {} {} {:?} {:?} {:?}", min.evaluations, min.energy.to_bits(), '
        'min.steps, min.norm.to_bits(), min.stop, pose_bits(base), scalar_bits(&self.step));')
    search = before(search, "            if improved {",
        '            eprintln!("M {} {} {} {}", rng.0, draw, accepted, improved);')
    search = before(search, "                state.energy = local.optimize(",
        '                eprintln!("F");')
    search += """
fn scalar_bits(x: &[f64]) -> Vec<u64> { x.iter().map(|v| v.to_bits()).collect() }
fn point_bits(x: &[Point]) -> Vec<u64> { x.iter().flatten().map(|v| v.to_bits()).collect() }
fn pose_bits(p: &Pose) -> (Vec<u64>, Vec<u64>, Vec<u64>) {
    (point_bits(&p.xyz), scalar_bits(&p.center), scalar_bits(&p.angles))
}
"""
    pose = before(pose, "        if !self.plan.matches(torsions) { return None; }",
                  '        eprintln!("@project");')
    return minimizer, search, pose


def instrument(source, dest, arm, *, audit=False):
    if arm not in ARMS or (arm == "poison" and not audit):
        raise ValueError("expected control, defer or audited poison")

    def pinned(name):
        data = (source / name).read_bytes()
        if sha256(data).hexdigest() != PINS[name]:
            raise ValueError(f"changed source {name}")
        return data.decode()

    minimizer, search, pose = map(pinned, PINS)
    if audit:
        minimizer, search, pose = _audit(minimizer, search, pose)
    if arm != "control":
        minimizer = _step(minimizer)
        search = _trial(search, arm == "poison", audit)
        penalty = PENALTY
        if audit:
            penalty = once(penalty, "        let mut penalty = 0.0;",
                           '        eprintln!("@screen");\n        let mut penalty = 0.0;')
        pose += penalty
    dest.mkdir()
    for name, body in zip(PINS, (minimizer, search, pose), strict=True):
        (dest / name).write_text(body)


def synthetic_packets():
    fixture = (Path(__file__).with_name("derivatives.rs")).read_text().split(
        'const GRADIENT_INPUT: &str = "', 1)[1].split('";', 1)[0]
    one = "RD3 -4 -4 -4 4 4 4 1  1 0 0 0 0  0 0 0 6 0 2 0 0  1 "
    rigid = one + "1 0 0 0 0  1 0 0 6 0 2 0 0  0 0 0"
    inward = one + """5 4 2 0 0
        -1 0 1 6 0 2 0 0  -1 0 0 6 0 2 0 0  0 0 0 6 0 2 0 0
        0 -1 0 6 0 2 0 0  0 -1 1 6 0 2 0 0
        0 1 1 2 2 3 3 4
        0 1 2 3 1.5707963267948966 3 2 3 4 0
        4 3 2 1 -1.5707963267948966 3 2 1 0 0
        0 0 0"""
    for name, data, fixed in (("free", fixture, 0), ("fixed", fixture, 1),
                               ("rigid", rigid, 0), ("coupled", inward, 0)):
        for random in (0, 1):
            header = f"DOCK3 1 77237 2 4 6 2 {random} {fixed} 0 1000000 2 2 0 0 0 no 30 3 1 0 0 0 0 0"
            yield f"{name}-{random}", f"{header}\n{data}\n".encode(), 10 - 2 * random


def _number(word):
    raw = int(word)
    if not 0 <= raw < 2**64:
        raise ValueError("invalid binary64 word")
    value = struct.unpack(">d", raw.to_bytes(8, "big"))[0]
    if not math.isfinite(value):
        raise ValueError("nonfinite solve")
    return value


def _check(log, candidate, solves, refinements, chains, local_limit, refine_limit):
    lines = iter(log.splitlines())
    stats = Counter(search_calls=0, refine_calls=0, screens=0, fallback=0, deferred=0,
                    extra_reductions=0, extra_terms=0, search_rejects=0, refine_rejects=0)

    def read(tag):
        line = next(lines, b"").split()
        if not line or line[0] != tag:
            raise ValueError(f"missing {tag!r} event")
        return line

    def flag(word):
        if word not in (b"false", b"true"):
            raise ValueError("invalid Monte Carlo flag")
        return word == b"true"

    for i in range(solves + refinements):
        refine = i >= solves
        if refine:
            read(b"F")
        _, rows, _, limit = read(b"B")
        if int(limit) != (refine_limit if refine else local_limit):
            raise ValueError("wrong solve budget")
        read(b"C")
        read(b"@project")
        _, first, raw_norm, *_ = read(b"I")
        energy = _number(first)
        current = first
        _number(raw_norm)
        calls, steps, alpha = 1, 0, 1.
        while True:
            event = next(lines, b"").split()
            if not event:
                raise ValueError("unfinished solve")
            if event[0] == b"S":
                if (int(event[1]) != calls or event[2] != current
                        or int(event[3]) != steps or steps > int(limit)):
                    raise ValueError("solve count, energy or steps diverged")
                _number(event[4])
                stats["refine_calls" if refine else "search_calls"] += calls
                break
            if (event[0] != b"T" or _number(event[1]) != alpha or alpha < 2.**-15
                    or event[3] != b"true" or _number(event[2]) >= 0):
                raise ValueError("unexpected trial schedule")
            predicted = _number(event[2])
            read(b"C")
            calls += 1
            marker = next(lines, b"")
            screened = marker == b"@screen"
            if screened:
                if not candidate or refine:
                    raise ValueError("ordinary solve screened")
                stats["screens"] += 1
                marker = next(lines, b"")
            elif candidate and not refine:
                stats["fallback"] += 1
            _, word, decision = read(b"R")
            new = _number(word)
            passed = new < energy and new <= energy + 0.0001 * predicted
            if decision != (b"true" if passed else b"false"):
                raise ValueError("incorrect Armijo result")
            if marker == b"@defer" and screened and not passed:
                stats["deferred"] += 1
            elif marker == b"@project":
                if screened:
                    stats["extra_reductions"] += 1
                    stats["extra_terms"] += int(rows)
            else:
                raise ValueError("invalid projection or deferral")
            if passed:
                norm = read(b"N")
                _number(norm[1])
                current, energy, steps, alpha = word, new, steps + 1, 1.
            else:
                alpha *= 0.5
                stats["refine_rejects" if refine else "search_rejects"] += 1
        if refine:
            continue
        if i % (solves // chains) == 0:
            incumbent = best = energy
            continue
        _, state, draw, accepted, improved = read(b"M")
        uphill = flag(draw)
        if (not 0 <= int(state) < 2**64 or (uphill and energy <= incumbent)
                or flag(accepted) != (energy <= incumbent or uphill)
                or flag(improved) != (energy < best)):
            raise ValueError("inconsistent Monte Carlo decision")
        if energy < best:
            best = energy
        if energy <= incumbent or uphill:
            incumbent = energy
    if next(lines, None) is not None:
        raise ValueError("extra trace after refinement")
    return stats


def compare(runs, solves, refinements):
    """Check the three audited arms on the two frozen single-worker schedules."""
    if (solves, refinements) == (20, 1):
        schedule = 1, 24, 5
    elif solves in (8, 10) and refinements == 2:
        schedule = 2, 6, 2
    else:
        raise ValueError("unexpected schedule")
    if set(runs) != set(ARMS):
        raise ValueError("unexpected arms or schedule")
    reference = None
    counts = None
    for arm in ARMS:
        reply, log = runs[arm]
        stats = _check(log, arm != "control", solves, refinements, *schedule)
        tape = b"".join(line for line in log.splitlines(keepends=True) if not line.startswith(b"@"))
        if not reply.startswith(f"poses 0 {refinements}\n".encode()):
            raise ValueError("missing reply")
        if arm == "control":
            reference = (reply, tape)
        elif reference != (reply, tape):
            raise ValueError("output or callback words changed")
        if arm == "defer":
            counts = stats
        elif arm == "poison" and log != runs["defer"][1]:
            raise ValueError("poison control changed the projection schedule")
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    instrument(args.source, args.dest, args.arm, audit=args.audit)
