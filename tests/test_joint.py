"""Reject small changes to individual table rows in the mixed cutoff diagnostic."""
import math
from types import SimpleNamespace

import pytest

from bench import check_bins, check_joint, check_surface
from bench.check_alignment import word


def test_mixed_protocol_checks_each_returned_table_word(monkeypatch):
    # Isolate the cross-operation comparison. The full gate also runs the
    # mixed stream, fresh norm and alignment probes against the real binary.
    def reply(argv, *, input, **kwargs):
        lines = []
        for request in input.splitlines():
            op = request.split()[0]
            if op == "bins":
                lines.append("bins")
            elif op == "surface":
                lines.append("surface")
            elif op == "table":
                delta = 1e-10 if len(lines) == 2 else 0.
                radius = [8., 8., 8., 8., 8. + 2.**-49, 10.][len(lines)//3]
                lines.append(str(word(-30./(1. + math.exp(3.*(1.-radius))) + delta)))
            else:
                raise AssertionError(op)
        return SimpleNamespace(stdout="\n".join(lines)+"\n")

    monkeypatch.setattr(check_bins, "verify", lambda row, answer: None)
    monkeypatch.setattr(check_surface, "verify", lambda row, answer: (row[3] > 0, False))
    monkeypatch.setattr(check_joint.subprocess, "run", reply)
    from bench import check_table

    def replay(binary, rows, answers):
        assert len(rows) == len(answers) == 6
        check_table.verify_accumulation([-30./(1.+math.exp(-21.))], answers[0])

    monkeypatch.setattr(check_table, "replay_rows", replay)
    with pytest.raises(ValueError, match="ordered addition"):
        check_joint.check("probe")
