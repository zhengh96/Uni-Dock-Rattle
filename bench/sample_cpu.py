"""Sample one Linux x86-64 ELF and its threads. Requires GNU readelf.

cc -O2 -Wall -Wextra -Werror bench/cpu_sampler.c -o /tmp/cpu_sampler
taskset -c 0 python3 bench/sample_cpu.py --collector /tmp/cpu_sampler --output records.json \
    -- ./engine args... < input > output

Use the same CPU mask as the baseline. The target must keep that affinity
and spawn no subprocesses. Allow five pages of locked memory per CPU.
The first executable mapping must be the program itself, as in Linux ELF
exec. A later mapping can also belong to an interpreter or shared library.
Capture also writes records.json.raw and records.json.identity.json, overridable
with --raw and --identity. Record the identity file's SHA256 independently.
Replay a copied ELF using its original device and inode only after that check:
python3 bench/sample_cpu.py --replay ./engine --raw records.json.raw \
    --identity records.json.identity.json --identity-sha256 "$REVIEWED_SHA256" \
    --output rebuilt.json

Loss counts are those emitted by the kernel. Old kernels cannot report pending
losses at exit. An incomplete thread history invalidates a recording.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess


MMAP, LOST, EXIT, THROTTLE, UNTHROTTLE, FORK = 1, 2, 4, 5, 6, 7
SAMPLE, MMAP2, LOST_SAMPLES = 9, 10, 13


def executable_ranges(binary):
    with binary.open("rb") as elf:
        header = elf.read(20)
    if (len(header) != 20 or header[:6] != b"\x7fELF\x02\x01" or
            struct.unpack_from("<HH", header, 16) not in ((2, 62), (3, 62))):
        raise ValueError("expected a Linux x86-64 executable or PIE")
    text = subprocess.check_output(["readelf", "-lW", binary], env={**os.environ, "LC_ALL": "C"})
    ranges = []
    for line in text.splitlines():
        fields = line.split()
        if fields[:1] == [b"LOAD"] and b"E" in b"".join(fields[6:-1]):
            start, size = int(fields[1], 16), int(fields[4], 16)
            ranges.append((start, start + size))
    if not ranges:
        raise ValueError("missing executable PT_LOAD")
    return ranges


def read_exact(stream, n):
    data = stream.read(n)
    if len(data) != n:
        raise ValueError("truncated perf stream")
    return data


def events(stream):
    while header := stream.read(8):
        if len(header) != 8:
            raise ValueError("truncated perf header")
        kind, misc, size = struct.unpack("<IHH", header)
        if size < 24 or size % 8:
            raise ValueError("invalid perf record length")
        body = read_exact(stream, size - 8)
        # IP,TID,TIME for samples. With sample_id_all, all other records
        # end in the same TID,TIME pair, including executable mappings.
        time_ns, = struct.unpack_from("<Q", body, len(body) - 8)
        yield time_ns, kind, misc, body


def mapping(kind, misc, body, identity):
    name_at = 32 if kind == MMAP else 64
    if len(body) <= name_at + 16 or b"\0" not in body[name_at:-16]:
        raise ValueError("invalid perf mapping")
    start, length, offset = struct.unpack_from("<QQQ", body, 8)
    # Legacy MMAP records can supersede a mapping but lack inode evidence.
    match = (kind == MMAP2 and misc & 7 == 2 and not misc & (1 << 14)
             and struct.unpack_from("<IIQ", body, 32) == identity
             and struct.unpack_from("<I", body, 56)[0] & 4)
    return start, start + length, offset if match else None


def file_offset(ip, mappings, ranges):
    for start, stop, offset in reversed(mappings):
        if start <= ip < stop:
            if offset is not None:
                pos = offset + ip - start
                if any(a <= pos < b for a, b in ranges):
                    return pos
            break
    return None


def task_event(kind, body, live):
    if len(body) != 40:
        raise ValueError("invalid task record")
    owner, parent, tid, ptid, _, caller, caller_tid, _ = struct.unpack("<IIIIQIIQ", body)
    if kind == FORK:
        if (tid == 0 or tid in live or parent != owner or ptid not in live
                or (caller, caller_tid) != (owner, ptid)):
            raise ValueError("invalid thread ancestry")
        live.add(tid)
    else:
        if tid not in live or (caller, caller_tid) != (owner, tid):
            raise ValueError("invalid thread exit")
        live.remove(tid)


def _decode(raw, ranges, info):
    stream = io.BytesIO(raw)
    pid, = struct.unpack("<I", read_exact(stream, 4))
    if not pid or pid != info["pid"]:
        raise ValueError("invalid perf pid")
    identity = info["device_major"], info["device_minor"], info["inode"]
    live = {pid}
    missing = set(ranges)
    if not missing:
        raise ValueError("no executable PT_LOAD")
    mappings, samples, last = [], [], {}
    lost = 0
    for t, kind, misc, body in sorted(events(stream), key=lambda e: e[0]):
        if kind in (LOST, LOST_SAMPLES):
            if len(body) != (32 if kind == LOST else 24):
                raise ValueError("invalid loss counter")
            lost += struct.unpack_from("<Q", body, len(body) - 24)[0]
        elif kind in (THROTTLE, UNTHROTTLE):
            raise ValueError("kernel throttled CPU sampling")
        elif kind in (MMAP, MMAP2, FORK, EXIT):
            if struct.unpack_from("<I", body)[0] != pid:
                raise ValueError("child processes are unsupported")
            if kind in (MMAP, MMAP2):
                owner, tid = struct.unpack_from("<II", body)
                if tid not in live or (owner, tid) != struct.unpack_from("<II", body, len(body) - 16):
                    raise ValueError("invalid mapping thread")
                entry = mapping(kind, misc, body, identity)
                start, stop, offset = entry
                if not mappings and (tid != pid or offset is None):
                    raise ValueError("initial MMAP2 does not identify the target executable")
                mappings.append(entry)
                if tid == pid and offset is not None:
                    missing = {(a, b) for a, b in missing if not offset <= a < b <= offset + stop - start}
            else:
                task_event(kind, body, live)
        elif kind == SAMPLE:
            if len(body) != 24:
                raise ValueError("invalid sample")
            ip, owner, tid, _ = struct.unpack("<QIIQ", body)
            if missing:
                raise ValueError("sample without target executable MMAP2")
            if owner != pid or tid not in live or t <= last.get(tid, -1):
                raise ValueError("foreign or duplicate CPU sample")
            last[tid] = t
            pos = file_offset(ip, mappings, ranges) if misc & 7 == 2 else None
            samples.append(dict(seq=len(samples), tid=tid, time_ns=t, ip=pos, inline=None))
        else:
            raise ValueError(f"unexpected perf record {kind}")
    if missing:
        raise ValueError("missing target executable MMAP2")
    if live:
        raise ValueError("incomplete thread history")
    return dict(schema="cpu-samples-v1", backend="native", event="cpu-clock",
                frequency_hz=997, scope="process-all-threads", pid=pid, lost=lost,
                binary=info["binary_sha256"], samples=samples)


def binary_digest(binary):
    with binary.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def capture(stream, binary, ranges):
    """Decode only on the recording host, using the original executable inode."""
    raw = stream.read()
    pid, = struct.unpack("<I", read_exact(io.BytesIO(raw), 4))
    st = binary.stat()
    info = dict(schema="cpu-sample-identity-v1", pid=pid, binary_sha256=binary_digest(binary),
                raw_sha256=hashlib.sha256(raw).hexdigest(), device_major=os.major(st.st_dev),
                device_minor=os.minor(st.st_dev), inode=st.st_ino)
    return _decode(raw, ranges, info), info


def normalize(stream, binary, ranges):
    return capture(stream, binary, ranges)[0]


def replay(raw_path, binary_path, identity_path, identity_sha256):
    """Rebuild records with an independently reviewed capture identity digest."""
    manifest = Path(identity_path).read_bytes()
    if hashlib.sha256(manifest).hexdigest() != identity_sha256:
        raise ValueError("identity digest mismatch")
    info = json.loads(manifest)
    integers = {"device_major", "device_minor", "inode", "pid"}
    if (not isinstance(info, dict) or set(info) != integers | {"schema", "binary_sha256", "raw_sha256"}
            or info["schema"] != "cpu-sample-identity-v1"
            or any(type(info[k]) is not int or info[k] < 0 for k in integers) or not info["inode"]):
        raise ValueError("invalid capture identity")
    raw = Path(raw_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != info["raw_sha256"]:
        raise ValueError("raw stream digest mismatch")
    binary = Path(binary_path).resolve(strict=True)
    if binary_digest(binary) != info["binary_sha256"]:
        raise ValueError("binary digest mismatch")
    return _decode(raw, executable_ranges(binary), info)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--collector", type=Path)
    mode.add_argument("--replay", type=Path, metavar="ELF")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--identity", type=Path)
    parser.add_argument("--identity-sha256")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("refusing to replace existing records")
    if args.replay:
        if args.command or not (args.raw and args.identity and args.identity_sha256):
            parser.error("replay requires --raw, --identity and --identity-sha256 only")
        records = replay(args.raw, args.replay, args.identity, args.identity_sha256)
    else:
        if args.command[:1] != ["--"] or len(args.command) < 2 or args.identity_sha256:
            parser.error("expected -- ./engine [args...]")
        raw_path = args.raw or Path(f"{args.output}.raw")
        identity_path = args.identity or Path(f"{args.output}.identity.json")
        if (len({p.resolve() for p in (raw_path, identity_path, args.output)}) != 3
                or raw_path.exists() or identity_path.exists()):
            parser.error("raw, identity and output paths must be distinct and new")
        binary = Path(args.command[1]).resolve(strict=True)
        initial = binary.stat()
        ranges = executable_ranges(binary)
        with raw_path.open("x+b") as raw:
            fd = raw.fileno()
            child = subprocess.run([args.collector.resolve(), str(fd), *args.command[1:]],
                                   pass_fds=(fd,))
            if child.returncode:
                return child.returncode if child.returncode > 0 else 128 - child.returncode
            raw.seek(0)
            records, info = capture(raw, binary, ranges)
        final = binary.stat()
        if (not os.path.samestat(initial, final) or initial.st_ctime_ns != final.st_ctime_ns
                or initial.st_mtime_ns != final.st_mtime_ns):
            parser.error("target changed during sampling")
        with identity_path.open("x") as out:
            json.dump(info, out, separators=(",", ":"), sort_keys=True)
    with args.output.open("x") as out:
        json.dump(records, out, separators=(",", ":"))
    if records["lost"] or not records["samples"]:
        parser.error(f'captured {len(records["samples"])} samples, lost {records["lost"]}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
