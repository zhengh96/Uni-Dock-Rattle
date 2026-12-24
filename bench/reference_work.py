"""Single-worker internal-work diagnostic for upstream CPU bd2c5a8.

Generate three translation units beside reference_work.h in an empty
overlay. Compile with the original src/cpu on the include path. Read the
exclusive reference.work sidecar only after the diagnostic process exits.
"""
from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
import re
import struct


SOURCES = {
    "mc_cpu.cpp": "6fb4e4a7d5793312c90993a6675943c5bbfb0c155ce5d23466b78ed9cfb04c95",
    "bfgs_cpu.cpp": "465bac62b672fb1eb85ef472d61468778ac72370e91c24dd47e0dca9a949aa79",
    "optimize_cpu.cpp": "8765958a69fc65a4771fa6a69e4941af83f357ff1da52325621defc873085bbd",
    "mc_cpu.h": "042d4449b18733b234dc85fe5e6eaca825d9b9ea1236f53fdf57fa29f2eba94b",
    "bfgs_cpu.h": "f4016b357cefbaf83507fe0e227df2dd932d7eabfb2f8f08c213f15908e69ac8",
    "optimize_cpu.h": "d525e9722fb7e28df31003c5f3566284244e56fd1e717b24716ee1a2c8b0e16f",
    "score_cpu.cpp": "401b72426f008e7b49f95847a99a223f66eb68271478e7450125b197f61cc1ba",
    "task_cpu.cpp": "c1be024f96efe9fecd0cee64f07737307c67a086b96b371ddfe9b8d7b4627bb4",
}


EDITS = {
    "mc_cpu.cpp": (
        ("int num_threads = omp_get_max_threads();",
         "int num_threads = omp_get_max_threads();\n"
         "    rw::start(num_threads, nflex, flex_topos[0].natom, exhaustiveness, mc_steps, opt_steps, seed, randomize);"),
        ("set_pose_deadline(POSE_TIMEOUT_SEC);",
         "auto& trace = rw::chains[pose_id];\n"
         "    trace.worker = omp_get_thread_num();\n"
         "    set_pose_deadline(POSE_TIMEOUT_SEC);"),
        ("if (pose_deadline_exceeded()) break;",
         "if (pose_deadline_exceeded()) { trace.deadline = 1; break; }\n"
         "        rw::current = &trace.proposals[trace.count++];"),
        ("mutate_pose_cpu(&pose_candidate, &flex_topo, rng);",
         "mutate_pose_cpu(&pose_candidate, &flex_topo, rng);\n        ++trace.mutations;"),
        ("if (natom >= ENERGY_CEILING_MIN_ATOMS && quick_e > ENERGY_CEILING) {",
         "++trace.checks;\n        rw::current->quick = rw::bits(quick_e);\n"
         "        if (natom >= ENERGY_CEILING_MIN_ATOMS && quick_e > ENERGY_CEILING) {\n"
         "            rw::current->skipped = 1;"),
        ("if (accepted) {\n            // Update accepted pose",
         "rw::current->energy = rw::bits(pose_candidate.energy);\n"
         "        rw::current->accepted = accepted;\n"
         "        if (accepted) {\n            // Update accepted pose"),
        ("if (pose_accepted.energy < best_e) {",
         "if (pose_accepted.energy < best_e) {\n                rw::current->improved = 1;"),
    ),
    "bfgs_cpu.cpp": (
        ("for (int trial = 0; trial < LINE_SEARCH_STEPS_CPU; trial++) {",
         "auto& line = rw::current->lines[rw::current->steps];\n"
         "    line = 10;\n    for (int trial = 0; trial < LINE_SEARCH_STEPS_CPU; trial++) {"),
        ("if (pose_deadline_exceeded()) break;\n\n        // Copy x",
         "if (pose_deadline_exceeded()) { line = 11 + trial; break; }\n\n        // Copy x"),
        ("// Armijo condition",
         "++rw::current->evaluations;\n        ++rw::current->attempts;\n        // Armijo condition"),
        ("if (e_new - e0 < LINE_SEARCH_C0_CPU * alpha * pg) {",
         "if (e_new - e0 < LINE_SEARCH_C0_CPU * alpha * pg) {\n            line = trial;"),
        ("alpha *= LINE_SEARCH_MULTIPLIER_CPU;",
         "++rw::current->rejected;\n        alpha *= LINE_SEARCH_MULTIPLIER_CPU;"),
        ("Real E = E_ori;",
         "if (max_steps != rw::current->limit) std::abort();\n"
         "    ++rw::current->evaluations;\n    rw::current->initial = rw::bits(E_ori);\n    Real E = E_ori;"),
        ("if (pose_deadline_exceeded()) break;\n\n        // Compute search direction",
         "if (pose_deadline_exceeded()) { rw::current->deadline = 1; break; }\n\n        // Compute search direction"),
        ("// Check convergence", "++rw::current->steps;\n        // Check convergence"),
        ("if (std::sqrt(gg) < 1e-5f) {",
         "if (std::sqrt(gg) < 1e-5f) {\n            rw::current->prior_gradient = 1;"),
        ("if (E > E_ori) {", "rw::current->last = rw::bits(E);\n"
                             "    if (E > E_ori) {\n        rw::current->rollback = 1;"),
        ("out_x->energy = E;", "out_x->energy = E;\n    rw::current->returned = rw::bits(E);"),
    ),
    "optimize_cpu.cpp": (
        ('spdlog::info("CPU Optimization: ',
         "if (rw::lines.empty() || npose < 1 || npose > 64 || refine_steps != 5 || "
         "exhaustiveness != 64 || omp_get_max_threads() != 1) std::abort();\n"
         '    spdlog::info("CPU Optimization: '),
        ("int global_idx = pose_inds[i];",
         "int global_idx = pose_inds[i];\n        rw::current = &rw::refined[i];\n"
         "        rw::current->chain = global_idx;\n        rw::current->worker = omp_get_thread_num();"),
        ('spdlog::info("CPU Optimization completed");',
         'rw::finish(npose);\n    spdlog::info("CPU Optimization completed");'),
    ),
}


def instrument(source: Path, dest: Path):
    files = {}
    for name, expected in SOURCES.items():
        path = source / name
        raw = path.read_bytes()
        if path.is_symlink() or sha256(raw).hexdigest() != expected:
            raise ValueError(f"unreviewed CPU source: {name}")
        if name in EDITS:
            text = raw.decode()
            for old, new in EDITS[name]:
                if text.count(old) != 1:
                    raise ValueError(f"ambiguous {name} observation: {old}")
                text = text.replace(old, new)
            files[name] = b'#include "reference_work.h"\n' + text.encode()
    files["reference_work.h"] = Path(__file__).with_suffix(".h").read_bytes()
    if dest.resolve().is_relative_to(source.resolve()):
        raise ValueError("diagnostic overlay must be outside the source directory")
    dest.mkdir()
    for name, data in files.items():
        with (dest / name).open("xb") as stream:
            stream.write(data)


def _float(word):
    value, = struct.unpack("<f", word.to_bytes(4, "little"))
    if not math.isfinite(value):
        raise ValueError("nonfinite reference energy")
    return value


def _local(fields, limit, skipped, totals):
    if len(fields) < 10:
        raise ValueError("truncated local return")
    calls, steps, attempts, rejected, prior, deadline, rollback, initial, last, returned, *codes = fields
    if skipped:
        if fields != [0] * 10:
            raise ValueError("work charged to skipped optimization")
        return dict(evaluations=0, steps=0, attempts=0, rejected_energy=0, stop="Skipped")
    # Code 0..9 is the accepted trial's index, 10 exhausts the line.
    # 11+k exits before evaluating trial k and need not stop the outer loop directly.
    if (steps != len(codes) or steps > limit or prior + deadline > 1 or rollback > 1
            or (prior and not steps) or (not prior and deadline != (steps < limit))
            or any(c > 10 for c in codes[:-1]) or (codes and codes[-1] > 20)):
        raise ValueError("invalid iteration counts or termination flags")
    exhausted = codes.count(10)
    expired = bool(codes and codes[-1] > 10)
    empty = bool(codes and codes[-1] == 11)
    decreases = steps - exhausted - int(expired)
    if (calls != 1 + attempts or attempts != rejected + decreases
            or rejected != sum(c if c <= 10 else c - 11 for c in codes)):
        raise ValueError("inconsistent line trials, rejections or evaluations")
    if ((not steps and initial != last) or (empty and last != 0)
            or rollback != (_float(last) > _float(initial))
            or returned != (initial if rollback else last)):
        raise ValueError("inconsistent rollback or final energy")
    totals.update(optimizations=1, evaluations=calls, steps=steps, attempts=attempts,
                  rejected_energy=rejected, armijo=decreases, prior_gradient=prior,
                  bfgs_deadlines=deadline, line_deadlines=int(expired), empty_lines=int(empty),
                  rollbacks=rollback, exhaustions=exhausted, at_limit=int(steps == limit),
                  iterations=int(not (prior or deadline)))
    return dict(evaluations=calls, steps=steps, attempts=attempts, rejected_energy=rejected,
                lines=codes, stop="PriorGradient" if prior else "Deadline" if deadline else "Iterations",
                line_deadline=expired, rollback=bool(rollback), initial_bits=initial,
                last_bits=last, returned_bits=returned)


def parse(text):
    """Read one complete reference.work. Steps count pose copies, including rejected lines."""
    if isinstance(text, bytes):
        text = text.decode("ascii")
    rows = iter(text.removesuffix("\n").split("\n"))

    def read(tag, minimum):
        line = next(rows, "")
        if not re.fullmatch(tag + r"(?: (?:0|[1-9][0-9]{0,9}))+", line):
            raise ValueError(f"expected {tag} record")
        values = [int(s) for s in line.split()[1:]]
        if len(values) < minimum or any(n >= 2**32 for n in values):
            raise ValueError(f"malformed {tag} record")
        return values

    seed, atoms, count, positions, limit, refine, nref = read("reference1", 7)
    if (seed not in (1234567, 20261219, 77237) or not atoms or count != 64 or positions != 20
            or limit != (25 + atoms) // 3 or refine != 5 or not 1 <= nref <= count):
        raise ValueError("unrecognized reference budget")
    search = Counter(proposals=0, mutations=0, prechecks=0, skipped=0, mc_deadlines=0,
                     accepted=0, improved=0)
    refinement, chains = [], []
    for chain in range(count):
        index, worker, n, mutations, checks, cutoff = read("chain", 6)
        if (index != chain or worker or n > positions or not n == mutations == checks
                or cutoff != (n < positions)):
            raise ValueError("inconsistent chain, mutations or prechecks")
        search.update(proposals=n, mutations=mutations, prechecks=checks, mc_deadlines=cutoff)
        best = 1e9
        current = None
        proposals = []
        for step in range(n):
            i, k, quick, skipped, accepted, improved, energy, *fields = read("proposal", 17)
            value = _float(energy)
            quick_energy = _float(quick)
            if (i != chain or k != step or accepted > 1 or (not accepted and (not step or value < current))
                    or improved != (accepted and value < best)
                    or skipped != (atoms >= 600 and quick_energy > 1000)):
                raise ValueError("inconsistent proposal, precheck or incumbent")
            if accepted:
                current = value
            if improved:
                best = value
            local = _local(fields, limit, skipped, search)
            if (local.get("line_deadline") or local["stop"] == "Deadline") and step + 1 < positions:
                if step + 1 != n or not cutoff:
                    raise ValueError("continued a chain after its deadline")
            search.update(skipped=skipped, accepted=accepted, improved=improved)
            proposals.append(dict(chain=i, step=k, quick_bits=quick, skipped=bool(skipped),
                                  accepted=bool(accepted), improved=bool(improved), energy_bits=energy, **local))
        chains.append(dict(chain=chain, worker=worker, deadline=bool(cutoff), proposals=proposals))
    refined = Counter(proposals=nref)
    seen = set()
    for rank in range(nref):
        chain, order, worker, *fields = read("refine", 13)
        if order != rank or chain >= count or worker or chain in seen:
            raise ValueError("wrong refinement rank, worker or original chain")
        seen.add(chain)
        refinement.append(dict(chain=chain, rank=rank, worker=worker, **_local(fields, refine, False, refined)))
    if next(rows, "") != "end" or next(rows, None) is not None:
        raise ValueError("missing end or unexpected extra records")
    # A deadline or clash can suppress every search optimizer. Keep the same
    # counter schema as the observed refinement even in that case.
    for field in refined:
        search.setdefault(field, 0)
    return dict(seed=seed, atoms=atoms, limit=limit, chains=chains, refinement=refinement,
                search_totals=dict(search), refine_totals=dict(refined))
