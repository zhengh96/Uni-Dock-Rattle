"""Validate retention snapshots for one unbiased, single-ligand screen."""
from collections import Counter
from dataclasses import dataclass
import math

from bench.check_alignment import floating, word
from bench.check_clusters import oracle


STAGES = ("chain", "cluster", "refine", "pocket", "pool", "window", "rank", "distinct", "write")


@dataclass(frozen=True)
class Snapshot:
    identity: int
    energy: float
    xyz: tuple

    def state(self):
        return self.identity, self.pose()

    def pose(self):
        return word(self.energy), tuple(tuple(map(word, p)) for p in self.xyz)


def _value(text):
    bits = int(text)
    if str(bits) != text or not 0 <= bits < 2**64 or not math.isfinite(floating(bits)):
        raise ValueError("invalid binary64 trace word")
    return floating(bits)


def _representatives(earlier, later, mask, *, rank=False):
    keep = oracle(1., mask, [s.xyz for s in earlier])
    key = Snapshot.pose if rank else Snapshot.state
    if [key(earlier[i]) for i in keep] != [key(row) for row in later]:
        raise ValueError("wrong cluster representatives at the strict 1 Å cutoff")


def _order(row):
    # Finite total_cmp, including negative zero ahead of positive zero.
    return row.energy, math.copysign(1., row.energy), row.identity


def read(text, *, atoms, heavy, mask, chains, pool, limit, window):
    if not set(mask) <= set(range(atoms)) or len(set(mask)) != len(mask):
        raise ValueError("invalid clustering sites")
    if (not heavy or not set(heavy) <= set(range(atoms)) or len(set(heavy)) != len(heavy)
            or min(chains, pool, limit) <= 0 or not math.isfinite(window) or window < 0):
        raise ValueError("invalid trace dimensions")
    rows = {}
    lines = iter(text.splitlines())
    for header in lines:
        tag, stage, slot, identity, energy, size = header.split()
        if tag != "snapshot" or size != str(atoms):
            raise ValueError("wrong snapshot header")
        if not rows or stage != next(reversed(rows)):
            if len(rows) >= len(STAGES) or stage != STAGES[len(rows)]:
                raise ValueError("missing or out-of-order stage")
            rows[stage] = []
        if slot != str(len(rows[stage])) or not identity.isdecimal():
            raise ValueError("invalid position in snapshot")
        coords = []
        for _ in range(atoms):
            tag, x, y, z = next(lines, "").split()
            if tag != "xyz":
                raise ValueError("missing atom")
            coords.append(tuple(map(_value, (x, y, z))))
        rows[stage].append(Snapshot(int(identity), _value(energy), tuple(coords)))
    if tuple(rows) != STAGES:
        raise ValueError("incomplete trace")
    if sorted(r.identity for r in rows["chain"]) != list(range(chains)):
        raise ValueError("missing or duplicate chain")
    for stage in ("chain", "refine", "rank"):
        if rows[stage] != sorted(rows[stage], key=_order):
            raise ValueError("wrong score order")
    _representatives(rows["chain"], rows["cluster"], mask)
    if sorted(s.identity for s in rows["cluster"]) != sorted(s.identity for s in rows["refine"]):
        raise ValueError("refinement changed chain membership")
    if [r.state() for r in rows["refine"]] != [r.state() for r in rows["pocket"]]:
        raise ValueError("inactive inner box changed the refined list")
    if [r.state() for r in rows["pocket"][:max(pool, limit)]] != [r.state() for r in rows["pool"]]:
        raise ValueError("wrong rescore pool")
    bound = rows["pocket"][0].energy + window
    if [r.state() for r in rows["pool"] if r.energy <= bound] != [r.state() for r in rows["window"]]:
        raise ValueError("wrong energy window")

    def heavy_atoms(stage):
        return Counter(tuple(tuple(map(word, s.xyz[i])) for i in heavy) for s in rows[stage])

    if heavy_atoms("window") != heavy_atoms("rank"):
        raise ValueError("heavy atom coordinates changed during rescoring")
    for stage in ("rank", "distinct", "write"):
        if any(s.identity != i for i, s in enumerate(rows[stage])):
            raise ValueError("wrong output slot")
    _representatives(rows["rank"], rows["distinct"], mask, rank=True)
    if [r.pose() for r in rows["distinct"][:limit]] != [r.pose() for r in rows["write"]]:
        raise ValueError("unexpected final truncation")
    return rows


def check_output(rows, response, *, heavy_count):
    """Compare the actual, pre-SDF response with the last stage of a plain screen."""
    lines = iter(response.splitlines())

    def numbers(count):
        values = tuple(map(float, next(lines, "").split()))
        if len(values) != count or not all(math.isfinite(x) for x in values):
            raise ValueError("missing or invalid numeric output")
        return values

    if next(lines, "") != f"poses 0 {len(rows['write'])}":
        raise ValueError("wrong output count")
    for snapshot in rows["write"]:
        fields = numbers(21)
        coords = tuple(numbers(3) for _ in snapshot.xyz)
        pose = Snapshot(0, fields[0] + fields[20], coords)
        if pose.pose() != snapshot.pose() or fields[20] != 0 or fields[18] != heavy_count:
            raise ValueError("output score, coordinates or site count differs from trace")
        for _ in range(heavy_count):
            numbers(5)
        if next(lines, "") != "none":
            raise ValueError("expected a plain screen")
    if next(lines, None) is not None:
        raise ValueError("unexpected trailing response")
