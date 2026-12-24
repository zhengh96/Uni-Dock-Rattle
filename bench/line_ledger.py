"""Generate closed AnTT instances for the pinned line-search callback panel."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import subprocess
import tempfile

from tests.test_line_trial import cases, packet, word


NATIVE = "f8af70fe416f1ed3dfcc8c0b2f66c138a546c3a8942fb2b5e9cbbb9e7809e24a"
ROOT = Path(__file__).resolve().parents[1]
PANEL = {case[0]: case for case in cases()}
HEADER = """-- Generated from exact visit coordinates and the corresponding signed replies.
from Prim.Native.Nat use ℕ
use DockRoundoff.LineLedger as G
use DockRoundoff.LineTrial as L
from Physics use radius
from RattleFloats.Ieee use binary64, of_bits
from std.Bool use Bool, false, false≢true, true, true≢false
from std.List use List, [], ◌∷◌
from std.Path use refl, ◌≡◌

abbrev state : ℕ → ℕ → ℕ → L.State
state x e g = record { x = [ of_bits binary64 x ]; energy = of_bits binary64 e;
                        g = [ of_bits binary64 g ] }

"""


def _state(x, e, g):
    return f"(state {word(x)} {word(e)} {word(g)})"


def _round(tag, start, answers, events, contracts, hit, result):
    """Emit a witness for every reached slot, with no obligation after success."""
    calls = "absurd (true≢false miss)" if hit and len(contracts) < 16 else "tt"
    for live in reversed(contracts):
        check = "refl" if live else "absurd (false≢true h)"
        calls = f"(λ h. {check}, λ miss. {calls})"
    return f"""abbrev {tag}_start : L.State
{tag}_start = {start}
abbrev {tag}_plan : L.Plan
{tag}_plan = record {{ direction = {tag}_start.g; reply = G.lookup [{', '.join(answers)}] }}
abbrev {tag}_visits : List G.Event
{tag}_visits = [{', '.join(events)}]
abbrev {tag}_result : Bool × L.State
{tag}_result = ({str(hit).lower()}, {result})
pub {tag}_checked : G.Checked {tag}_start {tag}_plan {tag}_visits {tag}_result
{tag}_checked = (tt, {calls}, refl, refl)
pub {tag}_outcome : L.Outcome {tag}_start (L.trials {tag}_start {tag}_plan) {tag}_result
{tag}_outcome = G.certify {tag}_start {tag}_plan {tag}_visits {tag}_result {tag}_checked

"""


def _number(value):
    return struct.unpack(">d", int(value).to_bytes(8, "big"))[0]


def render(name, request, stdout):
    """Match the fixed request and hand oracle, then replay actual visit words."""
    _, limit, replies, expected, (x, e, norm, steps, reason) = PANEL[name]
    if request != packet(PANEL[name]):
        raise ValueError(f"{name}: unexpected script")
    visits = "".join(f"visit {word(p)}\n" for p in expected)
    end = f"end {word(x)} {word(e)} {word(norm)} {steps} {len(expected)} {reason}\n"
    if stdout != (visits + end).encode("ascii") or len(expected) != len(replies):
        raise ValueError(f"{name}: visit or end mismatch")
    *rows, final = stdout.splitlines()
    positions = [_number(row.split()[1]) for row in rows]
    x, e, norm = map(_number, final.split()[1:4])
    # The sole second round has y=0 and retains the initial identity Hessian.
    current = positions[0]
    energy, gradient = replies[0]
    start = _state(current, energy, gradient)
    cursor, accepted, stop = 1, 0, "iterations"
    source, slots, counts = [], [], []
    for i in range(1, limit + 1):
        tag = f"{name.replace('-', '_')}_{i}"
        answers, events, contracts = [], [], []
        hit = False
        for k in range(16):
            alpha = 2. ** -k
            trial = current - alpha * gradient
            slope = 0. + (trial - current) * gradient
            if not (slope < 0. and math.isfinite(trial)):
                contracts.append(False)
                continue
            if cursor >= len(positions) or word(positions[cursor]) != word(trial):
                raise ValueError(f"{name}: wrong position at visit {cursor}")
            position, reply = positions[cursor], replies[cursor]
            cursor += 1
            value, derivative = reply if reply is not None else (0., 0.)
            some = str(reply is not None).lower()
            live = reply is not None and math.isfinite(value)
            decision = live and value < energy and value <= energy + 1e-4 * slope
            contracts.append(live)
            events.append(f"({_state(position, value, derivative)}, {some})")
            if reply is not None:
                answers.append(f"(of_bits binary64 {word(alpha)}, record {{ some = true; "
                               f"energy = of_bits binary64 {word(value)}; "
                               f"gradient = [ of_bits binary64 {word(derivative)} ]; "
                               f"decision = {str(decision).lower()} }})")
            if decision and math.isfinite(derivative * derivative):
                if i < limit and derivative != gradient:
                    raise ValueError(f"{name}: unsupported secant update")
                hit = True
                accepted += 1
                current, energy, gradient = position, value, derivative
                break
        slots.append(len(contracts))
        counts.append(len(events))
        if not hit:
            stop = "line-search"
        elif gradient * gradient == 0.:
            stop = "gradient"
        last = stop != "iterations" or i == limit
        result = _state(x, e, gradient) if last else _state(current, energy, gradient)
        source.append(_round(tag, start, answers, events, contracts, hit, result))
        start = f"{tag}_result.1"
        if last:
            break
    if (cursor != len(positions) or accepted != steps or stop != reason or
            word(current) != word(x) or word(energy) != word(e) or
            word(math.sqrt(gradient * gradient)) != word(norm)):
        raise ValueError(f"{name}: model and end mismatch")
    source.append(f"pub {tag}_norm : radius (L.norm {start}) ≡ of_bits binary64 {word(norm)}\n"
                  f"{tag}_norm = refl\n\n")
    return "".join(source), dict(model_slots=slots, calls=counts, steps=steps, stop=stop)


def _digest(data):
    return sha256(data).hexdigest()


def _rebuild(out, digest):
    source = [HEADER]
    records = {}
    for name in PANEL:
        folder = out / name
        raw = {key: (folder / key).read_bytes() for key in ("request", "stdout", "stderr", "exit")}
        if raw["exit"] != b"0\n" or raw["stderr"]:
            raise ValueError(f"{name}: execution failed")
        text, record = render(name, raw["request"], raw["stdout"])
        record["sha256"] = {key: _digest(data) for key, data in raw.items()}
        source.append(text)
        records[name] = record
    data = "".join(source).encode("utf-8")
    inputs = ("bench/line_ledger.py", "bench/line_trial.rt", "tests/test_line_trial.py",
              "physics/src/minimize.rs", "physics/src/lib.rt", "physics/specs/Lib.antt",
              "roundoff/src/LineTrial.antt", "roundoff/src/LineLedger.antt")
    receipt = dict(probe_sha256=digest, module_sha256=_digest(data), records=records,
                   sources={path: _digest((ROOT / path).read_bytes()) for path in inputs})
    return data, (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()


def capture(program, out, digest=NATIVE):
    binary = program.read_bytes()
    if _digest(binary) != digest:
        raise ValueError("executable digest mismatch")
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        image = Path(tmp).resolve() / "probe"
        image.write_bytes(binary)
        image.chmod(0o500)
        for name, case in PANEL.items():
            folder = out / name
            folder.mkdir()
            request = packet(case)
            (folder / "request").write_bytes(request)
            try:
                run = subprocess.run([image], input=request, capture_output=True, timeout=10)
            except subprocess.TimeoutExpired as exc:
                (folder / "stdout").write_bytes(exc.stdout or b"")
                (folder / "stderr").write_bytes(exc.stderr or b"")
                (folder / "exit").write_bytes(b"timeout\n")
                raise
            (folder / "stdout").write_bytes(run.stdout)
            (folder / "stderr").write_bytes(run.stderr)
            (folder / "exit").write_bytes(f"{run.returncode}\n".encode())
            if run.returncode or run.stderr:
                raise ValueError(f"{name}: execution failed")
    module, receipt = _rebuild(out, digest)
    (out / "LineReceipts.antt").write_bytes(module)
    (out / "receipt.json").write_bytes(receipt)
    return _digest(receipt)


def verify(out, pin, digest=NATIVE):
    actual = (out / "receipt.json").read_bytes()
    if _digest(actual) != pin:
        raise ValueError("receipt digest mismatch")
    module, receipt = _rebuild(out, digest)
    if actual != receipt or (out / "LineReceipts.antt").read_bytes() != module:
        raise ValueError("reconstructed ledger mismatch")
    return json.loads(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    run = modes.add_parser("capture")
    run.add_argument("program", type=Path)
    run.add_argument("out", type=Path)
    check = modes.add_parser("verify")
    check.add_argument("out", type=Path)
    check.add_argument("pin")
    args = parser.parse_args()
    if args.mode == "capture":
        print(capture(args.program, args.out))
    else:
        verify(args.out, args.pin)
