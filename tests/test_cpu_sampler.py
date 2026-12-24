"""Synthetic perf ABI records plus a real Linux pthread workload."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PID = 37


def event(kind, payload, *, misc=2):
    return struct.pack("<IHH", kind, misc, len(payload) + 8) + payload


def mapping(path, start, time, *, kind=10, ino=None, offset=4096, prot=5):
    st = path.stat()
    payload = struct.pack("<IIQQQ", PID, PID, start, 4096, offset)
    if kind == 10:
        payload += struct.pack("<IIQQII", os.major(st.st_dev), os.minor(st.st_dev),
                               st.st_ino if ino is None else ino, 0, prot, 2)
    name = os.fsencode(path) + b"\0"
    return event(kind, payload + name + b"\0" * (-len(name) % 8) +
                 struct.pack("<IIQ", PID, PID, time))


def sample(ip, time, *, pid=PID, tid=PID, misc=2):
    return event(9, struct.pack("<QIIQ", ip, pid, tid, time), misc=misc)


def task(kind, tid, time, *, parent=PID):
    caller = parent if kind == 7 else tid
    return event(kind, struct.pack("<IIIIQIIQ", PID, PID, tid, parent, time, PID, caller, time))


def decode(tmp_path, *records):
    from bench.sample_cpu import normalize

    target = tmp_path / "engine"
    target.touch(exist_ok=True)
    raw = io.BytesIO(struct.pack("<I", PID) + b"".join(records))
    return normalize(raw, target, [(4096, 4352)])


def test_file_offsets_follow_mapping_time_and_only_executable_bytes(tmp_path):
    exe = tmp_path / "engine"
    exe.write_bytes(b"ELF fixture")
    base = 0x7FFF000000
    # Another CPU's ring can be drained before the initial MMAP.
    result = decode(tmp_path, sample(base + 8, 3, tid=40), sample(base - 8, 1),
                    mapping(exe, base, 0), task(7, 40, 2), sample(base + 255, 4),
                    sample(base + 256, 5), sample(base + 12, 6, misc=1),
                    mapping(exe, base, 7, ino=exe.stat().st_ino + 1), sample(base, 8),
                    task(4, PID, 9), task(4, 40, 10))
    assert result == {
        "schema": "cpu-samples-v1", "backend": "native", "event": "cpu-clock",
        "frequency_hz": 997, "scope": "process-all-threads", "pid": PID, "lost": 0,
        "binary": hashlib.sha256(exe.read_bytes()).hexdigest(),
        "samples": [
            {"seq": seq, "tid": tid, "time_ns": t, "ip": ip, "inline": None}
            for seq, (tid, t, ip) in enumerate([
                (PID, 1, None), (40, 3, 4104), (PID, 4, 4351),
                (PID, 5, None), (PID, 6, None), (PID, 8, None)])]}


def test_both_loss_counters_are_reported(tmp_path):
    trailer = struct.pack("<IIQ", PID, PID, 7)
    exe = tmp_path / "engine"
    exe.touch()
    records = decode(tmp_path, mapping(exe, 4096, 0), sample(0, 1),
                     event(2, struct.pack("<QQ", 85, 7) + trailer),
                     event(13, struct.pack("<Q", 2) + trailer), task(4, PID, 8))
    assert records["lost"] == 9


def test_target_requires_executable_mmap2_and_keeps_external_time(tmp_path):
    exe = tmp_path / "engine"
    exe.touch()
    library = tmp_path / "lib.so"
    library.touch()
    external = [mapping(library, 8192, 2), sample(8193, 3), task(4, PID, 4)]
    rows = decode(tmp_path, mapping(exe, 4096, 1), *external)["samples"]
    assert len(rows) == 1 and rows[0]["ip"] is None
    for wrong in [[], [mapping(exe, 4096, 1, kind=1)], [mapping(exe, 4096, 1, prot=1)],
                  [mapping(exe, 4096, 1, offset=8192)], [mapping(library, 4096, 1)]]:
        with pytest.raises(ValueError, match="MMAP2"):
            decode(tmp_path, *wrong, *external)


def test_a_loaded_library_cannot_stand_in_for_the_executed_elf(tmp_path):
    program = tmp_path / "program"
    library = tmp_path / "engine"
    program.touch()
    library.touch()
    with pytest.raises(ValueError, match="MMAP2"):
        decode(tmp_path, mapping(program, 4096, 1), mapping(library, 8192, 2),
               sample(8193, 3), task(4, PID, 4))


@pytest.mark.parametrize("bad", [
    [sample(4097, 2, tid=40)],
    [task(7, 40, 2, parent=39), sample(4097, 3, tid=40), task(4, 40, 4)],
    [task(7, 40, 2), task(7, 40, 3), task(4, 40, 4)],
    [task(7, 40, 2), task(4, 40, 3), sample(4097, 4, tid=40)],
    [task(7, 40, 2), sample(4097, 3, tid=40)],
    [task(4, PID, 2), sample(4097, 3)],
])
def test_requires_live_threads_and_complete_lifecycle(tmp_path, bad):
    exe = tmp_path / "engine"
    exe.touch()
    with pytest.raises(ValueError):
        decode(tmp_path, mapping(exe, 4096, 1), *bad, task(4, PID, 5))


@pytest.mark.parametrize("records", [
    [sample(1, 1)[:-1]], [sample(1, 1), sample(2, 1)], [sample(1, 1, pid=51)],
    [event(5, bytes(40))], [event(9, b"")], [event(1, b"")],
    [event(4, struct.pack("<I", 51) + bytes(36))],
    [event(7, struct.pack("<I", PID) + bytes(12))], [event(99, bytes(16))],
])
def test_corrupt_foreign_or_throttled_stream_fails(tmp_path, records):
    exe = tmp_path / "engine"
    exe.touch()
    with pytest.raises(ValueError):
        decode(tmp_path, mapping(exe, 4096, 0), *records, task(4, PID, 8))


WORKLOAD = r"""
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
static void *burn(void *arg) {
    volatile double sum = 1;
    for (int i = 0; i < 45000000; ++i)
        sum = sum * 0.9999999 + 0.25;
    return arg;
}
int main(int argc, char **argv) {
    if (argc != 2) return 33;
    if (atoi(argv[1])) return atoi(argv[1]);
    pthread_t worker;
    if (pthread_create(&worker, NULL, burn, NULL)) return 34;
    burn(NULL);
    if (pthread_join(worker, NULL)) return 35;
    int ch;
    while ((ch = getchar()) != EOF) putchar(ch);
    return 0;
}
"""


@pytest.mark.skipif(sys.platform != "linux" or platform.machine() != "x86_64",
                    reason="Linux x86-64 perf_event_open required")
@pytest.mark.parametrize("flags", [["-static", "-no-pie"], ["-fPIE", "-pie"]])
def test_native_samples_both_threads_and_preserves_streams(tmp_path, flags):
    collector, target, output = (tmp_path / name for name in ("collector", "target", "out.json"))
    cc = ["cc", "-O2", "-Wall", "-Wextra", "-Werror"]
    subprocess.run([*cc, ROOT / "bench/cpu_sampler.c", "-o", collector], check=True)
    subprocess.run([*cc, *flags, "-pthread", "-x", "c", "-", "-o", target],
                   input=WORKLOAD.encode(), check=True)
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))[:2]))
    command = ["taskset", "-c", cpus, sys.executable, ROOT / "bench/sample_cpu.py", "--collector", collector,
               "--output", output, "--", target]
    data = bytes(range(256)) * 1024
    result = subprocess.run([*command, "0"], capture_output=True, input=data, timeout=30)
    if (b"perf_event_open: Operation not permitted" in result.stderr or
            b"perf_event_open: Permission denied" in result.stderr) and not os.getenv("RATTLE_REQUIRE_PERF"):
        pytest.skip("perf_event_open denied by host")
    assert result.returncode == 0, result.stderr
    assert result.stdout == data
    lines = [line.split() for line in result.stderr.splitlines() if line.startswith(b"dock-rusage-us ")]
    assert len(lines) == 1
    _, user, system = lines[0]
    assert int(user) > 0 and int(system) >= 0
    records = json.loads(output.read_bytes())
    assert records["binary"] == hashlib.sha256(target.read_bytes()).hexdigest()
    assert records["lost"] == 0
    rows = records["samples"]
    assert len(rows) >= 20
    assert all(row["inline"] is None for row in rows)
    tids = {row["tid"] for row in rows if row["ip"] is not None}
    assert records["pid"] in tids and len(tids) == 2
    assert sum(row["ip"] is not None for row in rows) > len(rows) * 0.8
    from bench.sample_cpu import executable_ranges, normalize, replay

    raw, identity = tmp_path / "out.json.raw", tmp_path / "out.json.identity.json"
    anchor = hashlib.sha256(identity.read_bytes()).hexdigest()
    metadata = json.loads(identity.read_bytes())
    assert metadata == {
        "schema": "cpu-sample-identity-v1", "pid": records["pid"],
        "binary_sha256": records["binary"], "raw_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
        "device_major": os.major(target.stat().st_dev), "device_minor": os.minor(target.stat().st_dev),
        "inode": target.stat().st_ino,
    }
    with raw.open("rb") as stream, pytest.raises(ValueError, match="MMAP2"):
        normalize(stream, collector, executable_ranges(collector))
    copied = tmp_path / "copy"
    copied.write_bytes(target.read_bytes())
    assert copied.stat().st_ino != target.stat().st_ino
    assert replay(raw, copied, identity, anchor) == records
    with pytest.raises(ValueError):
        replay(raw, collector, identity, anchor)
    with pytest.raises(ValueError):
        replay(raw, copied, identity, "0" * 64)
    changed = tmp_path / "changed.bin"
    changed.write_bytes(raw.read_bytes() + sample(0, 1, pid=records["pid"], tid=records["pid"]))
    with pytest.raises(ValueError, match="raw"):
        replay(changed, copied, identity, anchor)
    changed_identity = tmp_path / "changed.json"
    changed_identity.write_text(json.dumps(dict(metadata, pid=records["pid"] + 1)))
    with pytest.raises(ValueError, match="pid"):
        replay(raw, copied, changed_identity, hashlib.sha256(changed_identity.read_bytes()).hexdigest())
    rebuilt = tmp_path / "rebuilt.json"
    subprocess.run([sys.executable, ROOT / "bench/sample_cpu.py", "--replay", copied,
                    "--raw", raw, "--identity", identity, "--identity-sha256", anchor,
                    "--output", rebuilt], check=True)
    assert rebuilt.read_bytes() == output.read_bytes()
    previous = output.read_bytes()
    assert subprocess.run([*command, "0"], capture_output=True).returncode != 0
    assert output.read_bytes() == previous
    other = tmp_path / "failed.json"
    command[command.index(output)] = other
    assert subprocess.run([*command, "23"], capture_output=True).returncode == 23
    assert not other.exists() and not (tmp_path / "failed.json.identity.json").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux per-process counters")
def test_dispatcher_need_not_forward_numerical_stderr(tmp_path):
    result = subprocess.run([sys.executable, ROOT / "bench/profile_process"], cwd=tmp_path,
                            input=b"request", capture_output=True, check=True,
                            env=dict(os.environ, PANEL_BINARY="/bin/cat", PANEL_MODE="plain"))
    assert result.stdout == b"request"
    assert (tmp_path / "usage.log").read_text().startswith("dock-rusage-us ")
