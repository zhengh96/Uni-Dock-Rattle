"""Distinguish permitted rounding choices from incorrect Gaussian data flow."""
import argparse
from decimal import Decimal, localcontext
import json
import math
from pathlib import Path

from bench.check_alignment import floating
from bench.check_numeric import bits
from bench.run import digest
from bench.pair_verdict import check_result


def witness(row):
    """Check two adjacent binary64 answers at the same represented input."""
    words = row["inputs"]
    if len(words) != 3 or any(type(x) is not int or not 0 <= x < 2**64 for x in words):
        raise ValueError("expected three binary64 input words")
    values = tuple(map(floating, words))
    if not all(abs(x) <= limit for x, limit in zip(values, (6, 1, 1))):
        raise ValueError("outside Gaussian theorem domain")
    left, right = row["preview"], row["native"]
    for result in (left, right):
        check_result(values, result)
    changed = [i for i in (2, 3) if left[i] != right[i]]
    if len(changed) != 1 or abs(left[changed[0]] - right[changed[0]]) != 1:
        raise ValueError("expected just one adjacent exponential")
    slot = changed[0]
    x, y = floating(left[slot]), floating(right[slot])
    with localcontext() as ctx:
        ctx.prec = 100
        target = Decimal(floating(left[slot - 2])).exp()
        midpoint = (Decimal(x) + Decimal(y)) / 2
        if target.next_minus() <= midpoint <= target.next_plus():
            raise ValueError("unresolved rounding midpoint")
        errors = [(Decimal(v) - target) / Decimal(math.ulp(v)) for v in (x, y)]
        closer = (target > midpoint) == (y > x)

    def steps(i):
        # Map signed bit patterns to consecutive keys in numerical order.
        def key(word):
            return (1 << 63) - word if word >> 63 else word
        return abs(key(left[i]) - key(right[i]))

    return dict(exponent_slot=slot, preview_error_ulps=float(errors[0]),
                native_error_ulps=float(errors[1]), native_closer=closer,
                energy_ulps=steps(6), slope_ulps=steps(7))


# The diagnostic selects two consecutive, zero-based evaluations of the second proposal.
SELECTED = {29: (13, 20), 30: (4, 11)}
PINS = {
    "preview": ("c1fe58496629426c75c93d44515c3f0b5d55cfdeae454fc9c46a1beed75baae7",
                "a9d5a7559663fba91dd65ad82779b130f04bd3a0ef88fac0c78e5573fd2a2d6f",
                "f62629758d8e3a9aeddcdfe960e062d281746a85f17ee089604dc35421066a1d"),
    "native": ("f9bd7abcd9cbfebdcecb6a3b3cd552a6d6e2a851b1ffd820f1e9c0d3ec9b7c27",
               "07f2ba626b8b7cb1105856a03d367bd6a12cd9bb17fdb9d50164846325f0a71e",
               "47a155309291af0c01dc9ae630ecd11c0c8f7c6034a5fcdb79b4faf19fc65cfc"),
}


def _sweeps(lines, gradients):
    index = 29
    found = {}
    before = False
    for line in lines:
        prefix, kind, i, j, *fields = line.split()
        if index not in SELECTED or prefix != "pair":
            raise ValueError("unexpected sweep")
        data = list(map(int, fields))
        if kind in ("before", "after"):
            if (i, j) != ("0", "0") or (kind == "after") != before or index not in found:
                raise ValueError("incomplete pair sweep")
            if kind == "after":
                if data != gradients[index]:
                    raise ValueError("gradient and evaluation disagree")
                index += 1
            before = not before
            continue
        if len(data) != 18 or before or kind not in ("inner", "outer"):
            raise ValueError("invalid pair row")
        if kind == "inner" and (int(i), int(j)) == SELECTED[index]:
            if index in found or data[2] != bits(0.5):
                raise ValueError("duplicate pair or unexpected intra factor")
            found[index] = data
    if index != 31:
        raise ValueError("unfinished trace")
    return found


def extract(preview, native, preview_gradients, native_gradients):
    a = _sweeps(preview, preview_gradients)
    b = _sweeps(native, native_gradients)
    rows = []
    for index, sites in SELECTED.items():
        if a[index][:3] != b[index][:3]:
            raise ValueError("different pair inputs")
        row = dict(evaluation=index, pair=list(sites), inputs=[a[index][1], bits(-0.0534), bits(-0.0034)],
                   preview=a[index][3:11], native=b[index][3:11])
        witness(row)
        rows.append(row)
    return rows


def retained(folder, arm):
    pairs, evaluations, response = (folder / name for name in ("pairs", "eval", "response"))
    if tuple(map(digest, (pairs, evaluations, response))) != PINS[arm]:
        raise ValueError(f"unrecognized {arm} trace")
    rows = evaluations.read_text().splitlines()
    if len(rows) != 37:
        raise ValueError("unexpected number of evaluations")
    gradients = {}
    for index in SELECTED:
        words = rows[index].split()
        if words[0] != "evaluation" or words[3] != "12" or len(words) != 310:
            raise ValueError("expected 12 optimization variables and 47 atoms")
        gradients[index] = list(map(int, words[-141:]))
    return pairs.read_text().splitlines(), gradients


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("preview", "native"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    left, ga = retained(args.preview, "preview")
    right, gb = retained(args.native, "native")
    print(json.dumps(extract(left, right, ga, gb), indent=2, sort_keys=True))
