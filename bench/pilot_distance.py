"""Retrospective V2000 distance lower bound in the unchanged receptor frame."""

from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from math import isfinite, sqrt
import re

from rdkit import Chem


SCALE = 10_000
MAX_TRIALS = 10_000_000


@dataclass
class _Graph:
    xyz: list
    neighbors: list
    labels: list


def _point(line, parsed):
    point = []
    for start, value in zip((0, 10, 20), parsed, strict=True):
        field = line[start:start+10]
        if not re.fullmatch(rb" *[+-]?[0-9]+\.[0-9]{4}", field) or len(field) != 10:
            raise ValueError("expected V2000 coordinates in four-decimal columns")
        integer = int(field.replace(b".", b""))
        # Only the original decimal field enters the distance calculation.
        if not isfinite(value) or round(value * SCALE) != integer:
            raise ValueError("RDKit and the V2000 coordinate grid disagree")
        point.append(integer)
    return tuple(point)


def _graph(mol, lines):
    if mol is None or len(lines) < 5 or not lines[3].rstrip().endswith(b"V2000"):
        raise ValueError("expected a valid V2000 molecule")
    if (int(lines[3][:3]) != mol.GetNumAtoms() or int(lines[3][3:6]) != mol.GetNumBonds()
            or mol.GetNumConformers() != 1 or not any(s.rstrip() == b"M  END" for s in lines)):
        raise ValueError("inconsistent V2000 atom, bond or conformer records")
    conf = mol.GetConformer()
    index, xyz, elements = {}, [], []
    for atom, line in zip(mol.GetAtoms(), lines[4:4+mol.GetNumAtoms()], strict=True):
        i = atom.GetIdx()
        point = _point(line, conf.GetAtomPosition(i))
        number = atom.GetAtomicNum()
        if not number or atom.HasQuery():
            raise ValueError("ambiguous atom identity")
        if number > 1:
            index[i] = len(xyz)
            xyz.append(point)
            elements.append(number)
    if not xyz:
        raise ValueError("no heavy atoms")
    neighbors = [set() for _ in xyz]
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        if bond.HasQuery():
            raise ValueError("ambiguous bond")
        if i in index and j in index:
            u, v = index[i], index[j]
            neighbors[u].add(v)
            neighbors[v].add(u)
    labels = [(elements[i], tuple(sorted(elements[j] for j in adj)))
              for i, adj in enumerate(neighbors)]
    return _Graph(xyz, neighbors, labels)


def _records(data, *, ranked):
    if not isinstance(data, bytes) or not data or b"\0" in data:
        raise ValueError("expected nonempty SDF bytes")
    data = data.replace(b"\r\n", b"\n")
    records = re.split(rb"(?m)^\$\$\$\$(?:\n|$)", data)
    if len(records) < 2 or records[-1].strip() or b"\r" in data:
        raise ValueError("incomplete SDF")
    with Chem.ForwardSDMolSupplier(BytesIO(data), removeHs=False, strictParsing=True) as reader:
        for block, mol in zip(records[:-1], reader, strict=True):
            graph = _graph(mol, block.split(b"\n"))
            rank = None
            if ranked:
                tags = re.findall(rb"(?m)^>[^\n]*<ud2_pose_index>", block)
                if len(tags) != 1 or not mol.HasProp("ud2_pose_index"):
                    raise ValueError("expected one pose index")
                text = mol.GetProp("ud2_pose_index")
                if not re.fullmatch("0|[1-9][0-9]*", text):
                    raise ValueError("invalid pose index")
                rank = int(text)
            yield rank, graph


def _costs(moving, fixed):
    if Counter(moving.labels) != Counter(fixed.labels):
        raise ValueError("different heavy-atom neighborhoods")
    # Local signatures only prune impossible images. Check every edge below.
    choices = [[j for j, target in enumerate(fixed.labels) if target == label]
               for label in moving.labels]
    order, earlier = [], {}
    remaining = set(range(len(choices)))
    while remaining:
        i = min(remaining, key=lambda k: (-len(moving.neighbors[k] - remaining), len(choices[k]), k))
        earlier[i] = moving.neighbors[i] - remaining
        remaining.remove(i)
        order.append(i)

    # One iterator per depth avoids recursion limits. Bijections preserving
    # all edges also preserve nonedges because the edge counts agree.
    assigned, used = {}, set()
    stack = [(iter(choices[order[0]]), 0)]
    trials = 0
    while stack:
        i = order[len(stack)-1]
        if i in assigned:
            used.remove(assigned.pop(i))
        options, cost = stack[-1]
        j = next(options, None)
        if j is None:
            stack.pop()
            continue
        trials += 1
        if trials > MAX_TRIALS:
            raise ValueError("graph search limit exceeded")
        if j in used or any(assigned[k] not in fixed.neighbors[j] for k in earlier[i]):
            continue
        cost += sum((x-y)**2 for x, y in zip(moving.xyz[i], fixed.xyz[j], strict=True))
        if len(stack) == len(order):
            yield cost
        else:
            assigned[i] = j
            used.add(j)
            stack.append((iter(choices[order[len(stack)]]), cost))


def check(crystal: bytes, poses: bytes, *, max_mappings=1_000_000) -> list[dict]:
    """Exhaustively minimize integer sumsq per rank or reject the entire input."""
    if type(max_mappings) is not int or max_mappings <= 0:
        raise ValueError("expected a positive mapping limit")
    (_, fixed), = _records(crystal, ranked=False)
    n = len(fixed.xyz)
    rows = {}
    for rank, moving in _records(poses, ranked=True):
        if rank in rows:
            raise ValueError("duplicate pose index")
        best = None
        for count, cost in enumerate(_costs(moving, fixed), start=1):
            if count > max_mappings:
                raise ValueError("mapping limit exceeded")
            if best is None or cost < best:
                best, ties = cost, 1
            elif cost == best:
                ties += 1
        if best is None:
            raise ValueError("no heavy-atom graph isomorphism")
        rows[rank] = dict(rank=rank, mappings=count, ties=ties, sumsq=best, n=n,
                          rmsd=sqrt(best / (n * SCALE**2)), under_2=best < n * (2*SCALE)**2)
    if not rows or rows.keys() != set(range(len(rows))):
        raise ValueError("incomplete pose indices")
    return [rows[i] for i in range(len(rows))]
