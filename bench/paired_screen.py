"""Stratified, paired structure bootstrap for the three virtual screens."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

import numpy as np

from bench.corpus import SCREENS, SHA, archive, unique
from bench.pose_count import validate_pose_count
from bench.run import digest, save
from bench.screen import checked_summary, identities


METRICS = ("auroc", "average_precision", "ef_0.5pct", "ef_1pct", "ef_5pct")
FIELDS = ("affinity", "pose")
SEEDS = (1234567, 20261219, 77237)
MODES = ("all_records", "unique_nonconflicting")
BOOT_SEED = 941021


def ranking(scores, hits):
    scores = np.asarray(scores, dtype=float)
    hits = np.asarray(hits)
    if (scores.ndim != 1 or not len(scores) or scores.shape != hits.shape
            or not np.isfinite(scores).all() or not np.isin(hits, [0, 1]).all()):
        raise ValueError("invalid ranking")
    order = np.argsort(scores, kind="stable")
    sorted_scores = scores[order]
    starts = np.r_[0, 1 + np.flatnonzero(sorted_scores[1:] != sorted_scores[:-1])]
    return order, starts, hits[order].astype(np.int64)


def weighted(plan, counts):
    """Rank once. Whole tied score blocks enter together, with integer frequency weights."""
    order, starts, labels = plan
    if (counts.ndim != 2 or counts.shape[1] != len(order) or not len(counts)
            or not np.issubdtype(counts.dtype, np.integer) or counts.min() < 0):
        raise ValueError("invalid multiplicities")
    weights = counts[:, order]
    size = np.add.reduceat(weights, starts, axis=1, dtype=np.int64)
    hit = np.add.reduceat(weights * labels, starts, axis=1, dtype=np.int64)
    seen = np.cumsum(size, axis=1)
    found = np.cumsum(hit, axis=1)
    n, p = seen[:, -1], found[:, -1]
    if (n < 200).any() or (p == 0).any() or (p == n).any():
        raise ValueError("undefined enrichment or missing class")
    auc = ((size - hit) * (found - 0.5 * hit)).sum(axis=1) / (p * (n - p))
    precision = np.divide(found, seen, where=seen > 0, out=np.zeros(seen.shape))
    ap = (hit * precision).sum(axis=1) / p
    results = [auc, ap]
    for denominator in (200, 100, 20):
        k = n // denominator
        cell = np.arange(len(n)), (seen >= k[:, None]).argmax(axis=1)
        # Only the unsampled portion of the last tied block is subtracted.
        expected = found[cell] - (seen[cell] - k) * hit[cell] / size[cell]
        results.append(expected * n / (k * p))
    return np.column_stack(results)


def draws(strata, count, seed, block=64):
    """A column per sorted structure, shared across all panels and score fields."""
    if not strata or min(count, block) < 1:
        raise ValueError("empty bootstrap")
    groups = defaultdict(list)
    for i, s in enumerate(sorted(strata)):
        groups[strata[s]].append(i)
    rng = np.random.Generator(np.random.PCG64(seed))
    for start in range(0, count, block):
        w = np.empty((min(count-start, block), len(strata)), dtype=np.int64)
        for cols in groups.values():
            n = len(cols)
            w[:, cols] = rng.multinomial(n, np.full(n, 1/n), len(w))
        yield w


def matched(source, left, right):
    for arm in (left, right):
        rows = arm["records"]
        if not source or rows.keys() != source.keys():
            raise ValueError("incomplete panel")
        for key, meta in source.items():
            row = rows[key]
            validate_pose_count(row.get("poses"))
            if any(row[k] != meta[k] for k in ("original", "structure", "label")):
                raise ValueError(f"invalid row {key}")
        checked_summary(arm)


def summarize_deltas(left, right, delta):
    lo, lower, hi = np.quantile(delta, [.025, .05, .975], axis=0, method="inverted_cdf")
    return {m: dict(reference=float(left[i]), candidate=float(right[i]),
                    delta=float(right[i] - left[i]), percentile95=[float(lo[i]), float(hi[i])],
                    one_sided_lower95=float(lower[i])) for i, m in enumerate(METRICS)}


def clusters(source):
    labels = defaultdict(lambda: defaultdict(set))
    for group, rows in source.items():
        for meta in rows.values():
            labels[meta["structure"]][group].add(meta["label"])
    return {s: tuple((g, tuple(sorted(v[g]))) for g in sorted(v)) for s, v in labels.items()}


def design(rows, columns, results, mode, field):
    members = defaultdict(list)
    for k in sorted(rows):
        members[rows[k]["structure"]].append(k)
    if mode == "all_records":
        sets = [[k] for k in sorted(rows)]
    else:
        sets = [v for v in members.values() if len({rows[k]["label"] for k in v}) == 1]
    idx = [columns[rows[v[0]]["structure"]] for v in sets]
    hits = [int(rows[v[0]]["label"] == "actives") for v in sets]
    plans = []
    for arm in results:
        values = [statistics.median(arm["records"][k][field] for k in v) for v in sets]
        plans.append(ranking(values, hits))
    return idx, plans


def compare(source, left, right, count):
    expected = {f"{g}/{s}" for g in source for s in SEEDS}
    if not expected or left.keys() != expected or right.keys() != expected:
        raise ValueError("missing or extra target/seed")
    strata = clusters(source)
    columns = {s: i for i, s in enumerate(sorted(strata))}
    plans = []
    for group in sorted(source):
        pairs = []
        for seed in SEEDS:
            key = f"{group}/{seed}"
            matched(source[group], left[key], right[key])
            pairs.extend([left[key], right[key]])
        for mode in MODES:
            for field in FIELDS:
                plans.append(design(source[group], columns, pairs, mode, field))

    def measure(w):
        out = []
        for idx, engines in plans:
            weights = w[:, idx]
            by_seed = np.stack([weighted(engine, weights) for engine in engines])
            out.append(by_seed.reshape(len(SEEDS), 2, len(w), len(METRICS)).mean(axis=0))
        return np.stack(out).reshape(len(source), len(MODES), len(FIELDS), 2, len(w), len(METRICS))

    points = measure(np.ones((1, len(strata)), dtype=np.int64))
    samples = np.empty((*points.shape[:3], count, len(METRICS)))
    offset = 0
    for w in draws(strata, count, BOOT_SEED):
        values = measure(w)
        samples[..., offset:offset+len(w), :] = values[:, :, :, 1] - values[:, :, :, 0]
        offset += len(w)

    def report(p, d):
        return {mode: {f: summarize_deltas(p[i,j,0,0], p[i,j,1,0], d[i,j])
                       for j, f in enumerate(FIELDS)} for i, mode in enumerate(MODES)}

    return dict(structures=len(strata), strata=len(set(strata.values())),
                groups={g: report(points[i], samples[i]) for i, g in enumerate(sorted(source))},
                mean=report(points.mean(axis=0), samples.mean(axis=0)))


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def run(args):
    manifest = read(args.manifest)
    if (manifest["archive"] != SHA or manifest["errors"]
            or len(set(args.groups)) != len(args.groups)):
        raise ValueError("invalid corpus or duplicate target")
    source = {}
    with archive(args.archive) as z:
        for group in args.groups:
            spec = manifest["systems"][group]
            identities(z, group, spec)
            source[group] = spec["molecules"]
    arms = []
    for path in (args.reference, args.candidate):
        data = read(path)
        if (data["archive"] != SHA or data["manifest"] != digest(args.manifest) or data["failures"] != {}
                or type(data["seeds"]) is not list or any(type(s) is not int for s in data["seeds"])
                or sorted(data["seeds"]) != sorted(SEEDS)):
            raise ValueError("failed or unmatched study")
        arms.append(data["results"])
    result = compare(source, *arms, 10_000)
    result.update(archive=SHA, manifest=digest(args.manifest), seeds=SEEDS,
                  reference=digest(args.reference), candidate=digest(args.candidate),
                  bootstrap=dict(samples=10_000, seed=BOOT_SEED, rng="PCG64", numpy=np.__version__))
    save(result, args.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("archive", "manifest", "reference", "candidate", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--groups", nargs="+", choices=SCREENS, default=SCREENS)
    run(parser.parse_args())
