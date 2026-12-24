"""Check the strict surface test and an untruncated signed restraint on identical coordinates."""
from decimal import Decimal, localcontext
import math
import subprocess

from bench import check_bins, check_surface, check_table
from bench.check_alignment import floating


def check(binary):
    rows = [(8., 0., -0., q, 0., 0.) for q in
            (2.**-53, math.ulp(0.), 0., -math.ulp(0.), -2.**-50, -2.)]
    payload = ""
    tables = [[(*row, -30.)] for row in rows]
    for row, table in zip(rows, tables, strict=True):
        payload += check_bins.request(row) + check_surface.request((*row, 1.9, 1.9))
        payload += check_table.request(table)
    proc = subprocess.run([binary], input=payload, text=True, capture_output=True, check=True, timeout=15)
    lines = proc.stdout.splitlines()
    outside = 0
    with localcontext() as ctx:
        ctx.prec = 100
        for row, bins, surface, table in zip(rows, lines[::3], lines[1::3], lines[2::3], strict=True):
            check_bins.verify(row, bins)
            admitted, _ = check_surface.verify((*row, 1.9, 1.9), surface)
            outside += int(not admitted)
            r = Decimal(row[0]) - Decimal(row[3])
            exact = -30 / (1 + (3 * (1 - r)).exp())
            if abs(Decimal(floating(int(table))) - exact) > Decimal(2)**-20:
                raise ValueError("restraint incorrectly omitted or changed near the contact cutoff")
    # A small stale output can satisfy the real error budget. Replay the
    # individual norm and energy operations outside the mixed stream.
    check_table.replay_rows(binary, tables, lines[2::3])
    if outside != 4:
        raise ValueError("missing strict boundary cases")
    return dict(rows=len(rows), outside=outside)
