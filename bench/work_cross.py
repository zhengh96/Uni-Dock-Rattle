"""Independent WORK01 counter audit of a closed DEV02 diagnostic directory.

Usage: python3 -I -S -B bench/work_cross.py DIAGNOSTIC JOB_SHA256 SUMMARY_SHA256
Use separately retained pins after the collector has exited and work_panel.finish
has independently replayed ordinary and observed SDFs. No docking or project imports.
Only complete observations with ok or mismatch status can be counted. This
checks counts, not event generation, energy computation, RNG, SDFs or ordinary paths.
"""
from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import struct
import sys


ARMS = ("reference", "candidate")
SEEDS = (1234567, 20261219, 77237)
ROSTER = "f5f7c7dae85ecdf64b74554204ec1a68dfa6fbfb88ccfb5e2faa6c599922a663"
PROGRAMS = dict(reference="c68e1da2b39868d03d1dc50060db47688a88a05ac309c8f0ece665cc1cd3b322",
                candidate="469d01ba350521ad769407f6d7e0a4cfcce39250fdbed2941f42edf30df7122d")
MISMATCH = "ValueError: different SDF bytes or file names from ordinary arm"


def require(condition, where):
    if not condition:
        raise ValueError(str(where))


def same(a, b, where):
    require(json.dumps(a, sort_keys=True, allow_nan=False) ==
            json.dumps(b, sort_keys=True, allow_nan=False), where)


def unique(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


def pinned(path, token):
    require(path.is_file() and not path.is_symlink(), path)
    data = path.read_bytes()
    require(sha256(data).hexdigest() == token, path)
    return data


def trace(blob, side, seed, atoms, limit):
    require(side in ARMS and type(seed) is int and seed in SEEDS and blob.endswith(b"\n")
            and type(atoms) is int and type(limit) is int and 0 < atoms
            and limit == (25 + atoms) // 3, "trace budget")
    lines = iter(blob.decode("ascii").splitlines())
    search, refine, mc = Counter(), Counter(), Counter()

    def read(tag):
        row = next(lines, "").split()
        require(row and row[0] == tag, tag)
        return row[1:]

    def numbers(words):
        require(all(w.isdigit() for w in words), "unsigned counters")
        return list(map(int, words))

    def ref_local(fields, cap, counts):
        calls, steps, attempts, rejected, prior, deadline, rollback, _, _, _, *codes = fields
        # Rebuild trials from per-line outcomes. A deadline at code 11 used zero calls.
        require(steps == len(codes) <= cap and all(k <= 10 for k in codes[:-1])
                and all(k <= 20 for k in codes), "reference lines")
        decreases = sum(k < 10 for k in codes)
        expired = sum(k > 10 for k in codes)
        rejects = sum(k if k <= 10 else k-11 for k in codes)
        require(rejected == rejects and calls == 1+attempts == 1+rejects+decreases
                and prior + deadline <= 1 and rollback <= 1 and (not prior or steps)
                and deadline == int(steps < cap and not prior), "reference conservation")
        counts.update(optimizations=1, evaluations=calls, steps=steps, attempts=attempts,
                      rejected_energy=rejects, armijo=decreases, prior_gradient=prior,
                      bfgs_deadlines=deadline, line_deadlines=expired, rollbacks=rollback,
                      exhaustions=codes.count(10), empty_lines=codes.count(11),
                      at_limit=int(steps == cap), iterations=1-prior-deadline)
        return expired or deadline

    def candidate_local(chain, step, cap, counts):
        *vals, stop = read("minimum")
        i, j, _, n, calls, _ = numbers(vals)
        tried, returned, finite, decreased, cart = numbers(read("effort"))
        exhausted = int(stop == "LineSearch")
        skipped = tried + 1 - calls
        # The unprojected zero start with identity inverse Hessian requires
        # actual calls throughout the first line. Later lines may skip trials.
        require((chain, step) == (i, j) and n <= cap and
                stop in ("Gradient", "Iterations" if n == cap else "LineSearch")
                and n + 16*exhausted <= tried <= 16*(n+exhausted)
                and n <= decreased <= finite <= returned < cart <= calls
                and 0 <= skipped <= (15*(n-1) + 16*exhausted if n else 0),
                "candidate conservation")
        counts.update(proposals=1, steps=n, evaluations=calls, cartesian=cart, attempts=tried,
                      skipped=skipped, no_return=calls-1-returned, nonfinite=returned-finite,
                      rejected_energy=finite-decreased, invalid_norm=decreased-n,
                      gradient=int(stop == "Gradient"), iterations=int(stop == "Iterations"),
                      line_search=exhausted, at_limit=int(n == cap))

    selected = []
    if side == "reference":
        *header, size = numbers(read("reference1"))
        same(header, [seed, atoms, 64, 20, limit, 5], "reference budget")
        search.update(proposals=0, mutations=0, prechecks=0, skipped=0, mc_deadlines=0,
                      accepted=0, improved=0)
        for i in range(64):
            chain, worker, count, mutations, checked, deadline = numbers(read("chain"))
            require(chain == i and worker == 0 and count == mutations == checked <= 20
                    and deadline == (count < 20), "reference chain")
            search.update(proposals=count, mutations=count, prechecks=count, mc_deadlines=deadline)
            for j in range(count):
                c, k, quick, skip, accept, improve, _, *fields = numbers(read("proposal"))
                require(quick < 2**32, "invalid reference precheck word")
                energy, = struct.unpack("<f", quick.to_bytes(4, "little"))
                require((c, k) == (i, j) and improve <= accept <= 1 and (j or accept)
                        and isfinite(energy) and skip == (atoms >= 600 and energy > 1000), "proposal")
                search.update(skipped=skip, accepted=accept, improved=improve)
                if skip:
                    same(fields, [0]*10, "skipped")
                elif ref_local(fields, limit, search):
                    require(j+1 == count, "continued after deadline")
        require(1 <= size <= 64, "refinement size")
        refine["proposals"] = size
        for i in range(size):
            chain, order, worker, *fields = numbers(read("refine"))
            require(i == order and worker == 0, "reference refinement")
            selected.append(chain)
            ref_local(fields, 5, refine)
        for key in refine:
            search.setdefault(key, 0)
        same(read("end"), [], "no end")
    else:
        *header, rot, ranged = read("work2")
        same(header, ["1", str(seed), "0", "64", "20", str(limit), "5", "true", "false", str(atoms)],
             "candidate budget")
        rot, ranged = numbers([rot, ranged])
        require(ranged <= rot, "torsions")
        for i in range(64):
            for j in range(20):
                candidate_local(i, j, limit, search)
                before, mutated, after, accept, improve = read("move")
                require(max(numbers([before, mutated, after])) < 2**64, "invalid stream word")
                require(accept in ("true", "false") and improve in ("true", "false")
                        and (improve == "false" or accept == "true")
                        and (j or accept == improve == "true"), "candidate move")
                mc.update(accepted=int(accept == "true"), improved=int(improve == "true"))
        size, = numbers(read("roster"))
        require(1 <= size <= 64, "candidate refinement size")
        for _ in range(size):
            chain, = numbers(read("refine"))
            selected.append(chain)
        for chain in selected:
            candidate_local(chain, 20, 5, refine)
        same(numbers(read("complete")), [size], "missing refinement")
    require(len(set(selected)) == size and max(selected) < 64 and next(lines, None) is None,
            "wrong chain roster or trailing events")
    return dict(search=dict(search), refine=dict(refine), refinement_chains=selected), mc


def aggregate(pairs):
    sums = {a: {phase: Counter() for phase in ("search", "refine")} for a in ARMS}
    budget = Counter(pairs=len(pairs), chains=64*len(pairs), search_positions=1280*len(pairs),
                     search_steps=0, max_refine_steps=64*5*len(pairs),
                     reference_refine_steps=0, candidate_refine_steps=0)
    for pair, mc in pairs:
        budget["search_steps"] += pair["reference"]["limit"] * 1280
        budget.update({"candidate_mc_"+key: value for key, value in mc.items()})
        for arm in ARMS:
            budget[arm+"_refine_steps"] += 5 * len(pair[arm]["refinement_chains"])
            for phase in ("search", "refine"):
                sums[arm][phase].update(pair[arm][phase])
    # The ceiling assumes every requested position enters the optimizer.
    # Refinement uses each arm's observed roster before local optimization.
    budget["reference_unentered"] = budget["search_positions"] - sums["reference"]["search"]["proposals"]
    for arm, trials in (("reference", 10), ("candidate", 16)):
        budget[arm+"_search_callback_ceiling"] = budget["search_positions"] + trials*budget["search_steps"]
        budget[arm+"_refine_callback_ceiling"] = (1 + trials*5)*sums[arm]["refine"]["proposals"]
    for kind, field in (("difference", "cartesian"), ("callback_difference", "evaluations")):
        delta = {p: sums["candidate"][p][field] - sums["reference"][p]["evaluations"]
                 for p in ("search", "refine")}
        sums[kind] = dict(delta, total=sum(delta.values()))
    budget["delta_including_prechecks"] = sums["difference"]["total"] - sums["reference"]["search"]["prechecks"]
    return sums, budget


def audit(root, job_sha, summary_sha):
    report = json.loads(pinned(root/"summary.json", summary_sha), object_pairs_hook=unique)
    job = json.loads(pinned(root/"job.json", job_sha), object_pairs_hook=unique)
    require(report["job"] == job_sha and job["programs"] == PROGRAMS and
            all(type(cpu) is int and cpu >= 0 for cpu in job["cpus"]) and
            len(job["cpus"]) == len(set(job["cpus"])) == len(job["lanes"]) == len(report["streams"]) == 3,
            "unexpected diagnostic claim")
    cases = report["cases"]
    names = {key.rsplit("/", 1)[0] for key in cases}
    require(all(re.fullmatch(r"PoseBuster/[A-Za-z0-9]+", name) for name in names) and
            sha256("\n".join(sorted(names)).encode()).hexdigest() == ROSTER and
            cases.keys() == {f"{name}/{seed}" for name in names for seed in SEEDS}, "incomplete grid")
    seen, moves = set(), {}
    statuses = {a: Counter() for a in ARMS}
    require(set(root.glob("lane-*.jsonl")) == {root/f"lane-{i}.jsonl" for i in range(3)}, "lane roster")
    for i, lane in enumerate(job["lanes"]):
        stream = pinned(root/f"lane-{i}.jsonl", report["streams"][i])
        require(stream.endswith(b"\n"), "unterminated lane")
        for item, line in zip(lane, stream.splitlines(), strict=True):
            arm, seed, name = item["arm"], item["seed"], item["system"]
            key = f"{name}/{seed}"
            require(arm in ARMS and type(seed) is int and key in cases and item["failed"] is False and
                    (key, arm) not in seen and cases[key].keys() == set(ARMS), "incomplete first round")
            seen.add((key, arm))
            out = cases[key][arm]
            same(json.loads(line, object_pairs_hook=unique), dict(item=item, outcome=out), key)
            dest = root/arm/str(seed)/name
            row = json.loads(pinned(dest/"observation.json", out["receipt"]), object_pairs_hook=unique)
            ok = out["status"] == "ok"
            require(ok or out["status"] == "mismatch", (key, arm, out["status"]))
            expected = dict(arm=arm, seed=seed, system=name, ordinary_result=item["result"],
                            ordinary_job=job["jobs"][arm], binary=PROGRAMS[arm],
                            affinity=[job["cpus"][i]], returncode=0, numerical_exit=0,
                            status=out["status"], failed=not ok, matched=ok, error=None if ok else MISMATCH)
            same({k: row[k] for k in expected}, expected, key)
            same([out[k] for k in ("failed", "matched", "affinity", "error")],
                 [not ok, ok, row["affinity"], row["error"]], key)
            statuses[arm][out["status"]] += 1
            file = f"run/{arm}.work"
            data, mc = trace(pinned(dest/file, row["sha256"][file]), arm, seed, out["atoms"], out["limit"])
            same({k: out[k] for k in data}, data, (key, arm, "counter disagreement"))
            if arm == "candidate":
                moves[key] = mc
    require(len(seen) == 2*len(cases), "missing observation")
    all_pairs, matched = [], []
    for key, pair in cases.items():
        a, b = pair["reference"], pair["candidate"]
        same([a["atoms"], a["limit"], a["seed"]], [b["atoms"], b["limit"], b["seed"]], key)
        require(type(a["seed"]) is int and type(a["atoms"]) is int and type(a["limit"]) is int
                and key.endswith("/"+str(a["seed"])), "seed or budget disagreement")
        all_pairs.append((pair, moves[key]))
        if a["matched"] and b["matched"]:
            matched.append((pair, moves[key]))
    out = dict(pairs=len(cases), diagnostic_pairs=len(all_pairs), matched_pairs=len(matched),
               eligible_for_all=len(matched) == len(cases))
    budgets = {}
    for kind, pairs in (("diagnostic", all_pairs), ("matched", matched)):
        out[kind], budgets[kind] = aggregate(pairs)
    same(out, report["summary"], "work_panel aggregate disagreement")
    return dict(job=job_sha, source=summary_sha, statuses=statuses, summary=out, budgets=budgets,
                qualified=False)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    print(json.dumps(audit(Path(sys.argv[1]), *sys.argv[2:]), sort_keys=True, indent=2))
