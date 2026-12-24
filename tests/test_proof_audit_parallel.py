import json
from pathlib import Path
import random
import time

import pytest

from scripts import proof_audit as audit

# 每个模块各取几条，覆盖 roundoff 的大目录复制和不同 entry
ROWS = ([r for r in audit.MUTATIONS if r[0] == "roundoff"][:6]
        + [r for r in audit.MUTATIONS if r[0] == "analysis"][:3]
        + [r for r in audit.MUTATIONS if r[0] == "kernel"][:3])


def changed_row(root, entry):
    # 从临时副本反推是哪一条变异：唯一一个与原文件不同、且恰为该变异替换结果的文件
    for row in ROWS:
        for file in (root / entry).rglob("*.antt"):
            original = audit.ROOT / row[0] / entry / file.relative_to(root / entry)
            if original.is_file() and file.read_text() == original.read_text().replace(row[2], row[3]) \
                    and row[2] in original.read_text():
                return row
    raise AssertionError(f"no registered mutation in {root}")


def fake_checker(rejected):
    # 按变异内容生成检查器报告；随机延时打乱完成顺序
    def report(root, entry):
        time.sleep(random.random() / 20)
        root = Path(root)
        if not root.name.startswith(".proof-audit-"):
            return dict(verdict="accepted", modules=[], sums=dict(admitted=7),
                        antt=dict(kernel_build="k"),
                        trust=dict(assumed=[], on_trust_by_module={}, cached_with_natives=[],
                                   native_extensions=["nat"], native_operations=[],
                                   native_answers=[], clean=True))
        row = changed_row(root, entry)
        owner, _, name = row[1].rpartition(".")
        status = "rejected" if row in rejected else "admitted"
        declaration = dict(name=name, status=status, depends_on_unadmitted=False,
                           errors=[dict(kind="TypeMismatch", finding=f"wrong {row[1]}")])
        return dict(verdict="rejected:user" if row in rejected else "accepted",
                    modules=[dict(name=owner, declaration_reports=[declaration])])
    return report


def test_parallel_output_matches_serial_byte_for_byte(monkeypatch):
    monkeypatch.setattr(audit, "report", fake_checker(ROWS))
    serial = json.dumps(audit.run(1, ROWS), indent=2, ensure_ascii=False)
    parallel = json.dumps(audit.run(4, ROWS), indent=2, ensure_ascii=False)
    assert serial == parallel
    assert [m["rejected"] for m in json.loads(parallel)["mutations"]] == [r[1] for r in ROWS]
    assert list(json.loads(parallel)["modules"]) == list(audit.MODULES)
    assert not list(audit.ROOT.glob(".proof-audit-*"))


@pytest.mark.parametrize("workers", [1, 4])
def test_any_failed_mutation_fails_the_audit_and_names_it(monkeypatch, workers):
    missed = ROWS[7]
    monkeypatch.setattr(audit, "report", fake_checker([r for r in ROWS if r != missed]))
    with pytest.raises(ValueError, match=f"direct rejection of {missed[1]}$"):
        audit.run(workers, ROWS)
    assert not list(audit.ROOT.glob(".proof-audit-*"))


@pytest.mark.parametrize("quota, expected", [("200000 100000", 2), ("50000 100000", 1),
                                             ("1600000 100000", 16), ("max 100000", 64)])
def test_cpu_quota_limits_the_default(tmp_path, monkeypatch, quota, expected):
    monkeypatch.setattr(audit.os, "sched_getaffinity", lambda pid: set(range(64)), raising=False)
    (tmp_path / "cpu.max").write_text(quota + "\n")
    assert audit.cpus(tmp_path / "cpu.max") == expected
    assert audit.cpus(tmp_path / "missing") == 64


def test_worker_count_is_configurable(monkeypatch):
    monkeypatch.delenv("PROOF_AUDIT_JOBS", raising=False)
    monkeypatch.setattr(audit, "cpus", lambda: 2)
    assert audit.jobs() == 1
    monkeypatch.setattr(audit, "cpus", lambda: 16)
    assert audit.jobs() == 8
    monkeypatch.setenv("PROOF_AUDIT_JOBS", "3")
    assert audit.jobs() == 3
    monkeypatch.setenv("PROOF_AUDIT_JOBS", "0")
    with pytest.raises(ValueError, match="PROOF_AUDIT_JOBS"):
        audit.jobs()
    monkeypatch.setenv("PROOF_AUDIT_JOBS", "two")
    with pytest.raises(ValueError):
        audit.jobs()
