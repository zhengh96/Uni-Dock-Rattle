"""COST01, development-only comparison of actual shortlist traversals."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("apart boundary dense pool repeated zero-radius zero-quota empty-mask full invalid "
          "short empty refill outside signed nan nonfinite inner reverse failure chains").split()


@dataclass(frozen=True)
class Row:
    pairs: int
    separations: int
    exact: int
    refines: int
    checks: int
    pushes: int
    quota_tests: int
    result: str

    @property
    def ids(self):
        if not self.result.startswith("ok "):
            raise ValueError("failed shortlist")
        return list(map(int, self.result.split()[2::8]))


def parse(text):
    rows = {}
    for line in text.splitlines():
        left, outcome = line.split(" | ")
        name, *stats = left.split()
        if name in rows or len(stats) != 7 or not all(w.isdecimal() for w in stats):
            raise ValueError("invalid or duplicated work record")
        if outcome not in ("none", "mask-panic"):
            token, n, *words = outcome.split()
            if (token != "ok" or not n.isdecimal() or int(n) > 64 or len(words) != 8 * int(n)
                    or not all(w.isdecimal() and int(w) < 2**64 for w in words)):
                raise ValueError("incomplete or malformed pose")
            ids = list(map(int, words[::8]))
            if max(ids, default=0) >= 64 or len(ids) != len(set(ids)):
                raise ValueError("invalid chain")
        rows[name] = Row(*map(int, stats), outcome)
    if list(rows) != LABELS:
        raise ValueError("missing or reordered fixture")
    return rows


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"changed instrumentation site in {path}: {old}")
    path.write_text(text.replace(old, new))


def instrument(src, arm):
    rmsd = src / "rmsd.rs"
    search = src / "search.rs"
    exact = src / "cutoff.rs"
    for path, site, index in (
        (rmsd, "if self.mask.is_empty()", 0),
        (rmsd, "sum = crate::accumulate(sum, separation(a, b).1);", 1),
        (exact, "if !radius.is_finite() || radius <= 0.0", 2),
        (search, "state.energy = local.optimize(", 3),
        (rmsd, "selected.push(pose);", 5),
    ):
        replace(path, site, f"crate::hit({index}); " + site)
    if arm != "base":
        replace(search, "|s| i < s.pose.xyz.len()", "|s| { crate::hit(4); i < s.pose.xyz.len() }")
        replace(rmsd, "if selected.len() == limit", "crate::hit(6); if selected.len() == limit")


def invoke(dest, label, cmd, **kwargs):
    (dest / f"{label}.json").write_text(json.dumps(cmd) + "\n")
    with (dest / f"{label}.stdout").open("wb") as out, (dest / f"{label}.stderr").open("wb") as err:
        result = subprocess.run(cmd, cwd=dest, stdout=out, stderr=err, timeout=90, **kwargs)
    (dest / f"{label}.exit").write_text(str(result.returncode) + "\n")
    result.check_returncode()


def measure(dest, arm):
    dest.mkdir()
    src = dest / "physics/src"
    shutil.copytree(ROOT / "physics/src", src)
    if arm != "base":
        apply_candidate(dest, arm)
    instrument(src, arm)
    (dest / "kernels.rs").write_text(render(ROOT))
    modules, sep, _ = (ROOT / "bench/dev_search.rs").read_text().partition("use std::io::")
    if not sep:
        raise ValueError("development module header changed")
    driver = dest / "bench/cost.rs"
    driver.parent.mkdir()
    driver.write_text(modules + (ROOT / "bench/shortlist_cost.rs").read_text())
    invoke(dest, "build", ["rustc", "--edition=2024", "-Ccodegen-units=1",
                           "bench/cost.rs", "-o", "cost"],
           env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(dest.resolve())))
    pin = digest(dest / "cost")
    invoke(dest, "trace", [str((dest / "cost").resolve())],
           env=dict(os.environ, RUST_BACKTRACE="0"))
    if pin != digest(dest / "cost"):
        raise ValueError("binary changed during run")
    rows = parse((dest / "trace.stdout").read_text())
    # Require the same bounds failures at the actual pair reader in both
    # guarded copies. A panic from the driver itself is never an observation.
    stderr = (dest / "trace.stderr").read_text()
    if arm == "unsafe":
        if stderr:
            raise ValueError("unexpected control stderr")
    elif (stderr.count("panicked at") != 2 or stderr.count("physics/src/rmsd.rs:") != 2
          or any(stderr.count(f"index out of bounds: the len is {n} but the index is {n}") != 1
                 for n in (0, 1))):
        raise ValueError("missing or changed bounds failure")
    paths = [driver, dest / "kernels.rs", dest / "cost", dest / "trace.stdout",
             dest / "trace.stderr", *sorted(src.glob("*.rs"))]
    (dest / "sha256.json").write_text(json.dumps(
        {str(p.relative_to(dest)): digest(p) for p in paths}, sort_keys=True, indent=2) + "\n")
    return rows


def apply_candidate(dest, arm):
    if arm not in ("bounded", "unsafe"):
        raise ValueError("unknown diagnostic arm")
    patch = ROOT / "bench/shortlist_cost.patch"
    shutil.copy(patch, dest / "scan.patch")
    invoke(dest, "apply", ["git", "apply", "--whitespace=error-all", "scan.patch"],
           env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(dest.resolve().parent)))
    if arm == "unsafe":
        # Ignore refinement, box, shape and rescore pool for positive write limits.
        replace(dest / "physics/src/search.rs",
                "let mut selected = cutoff.representatives_up_to",
                "let limit = if cfg.write > 0 { cfg.write } else { limit };\n"
                "        let mut selected = cutoff.representatives_up_to")


def compare(dest):
    dest.mkdir()
    runs = {arm: measure(dest / arm, arm) for arm in ("base", "bounded", "unsafe")}
    for name, old in runs["base"].items():
        new = runs["bounded"][name]
        if (new.result != old.result or new.refines != old.refines
                or new.pairs > old.pairs or new.separations > old.separations or new.exact > old.exact):
            raise ValueError(f"bounded scan changed the result or added comparisons in {name}")
    for name in ("inner", "reverse", "failure", "invalid", "short", "pool", "chains"):
        if runs["unsafe"][name].result == runs["base"][name].result:
            raise ValueError(f"missed control in {name}")
    return runs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    records = compare(parser.parse_args().directory)
    print("name pairs_before pairs_after separations_before separations_after exact_before "
          "exact_after refinement_calls shape_checks quota_tests")
    for label, before in records["base"].items():
        after = records["bounded"][label]
        print(label, before.pairs, after.pairs, before.separations, after.separations,
              before.exact, after.exact, after.refines, after.checks, after.quota_tests)
