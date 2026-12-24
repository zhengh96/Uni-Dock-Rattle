"""Capture and verify fixed scalar panels with the same native line-search probe."""
import argparse
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import tempfile


PROBE = "f8af70fe416f1ed3dfcc8c0b2f66c138a546c3a8942fb2b5e9cbbb9e7809e24a"


def _word(x):
    if Q(float(x)) != x:
        raise ValueError("inexact scripted reply")
    return int.from_bytes(pack(">d", x), "big")


def _rn(x):
    """One round to nearest binary64, then back to the exact rational."""
    return Q(float(x))


def _digest(raw):
    return sha256(raw).hexdigest()


def _inventory(folder, names):
    if folder.is_symlink() or not folder.is_dir() or {p.name for p in folder.iterdir()} != set(names):
        raise ValueError(f"unexpected inventory in {folder.name}")


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected regular file {path.name}")
    return path.read_bytes()


def _record(folder, result):
    (folder / "stdout").write_bytes(result.stdout or b"")
    (folder / "stderr").write_bytes(result.stderr or b"")
    status = "timeout" if isinstance(result, subprocess.TimeoutExpired) else result.returncode
    (folder / "exit").write_text(f"{status}\n")


@dataclass(frozen=True)
class ScalarPanel:
    study: str
    plan: str
    names: tuple[str, ...]
    request: Callable[[str], bytes]
    expected: Callable[[str], bytes]

    def review(self, out):
        """Recompute expected words and validate every file before forming a receipt."""
        cases = {}
        for name in self.names:
            folder = out / name
            expected_files = dict(request=self.request(name), stdout=self.expected(name), stderr=b"", exit=b"0\n")
            _inventory(folder, expected_files)
            cases[name] = {}
            for file, expected_bytes in expected_files.items():
                data = _read(folder / file)
                if data != expected_bytes:
                    raise ValueError(f"{name}: {file} mismatch")
                cases[name][file] = _digest(data)
        result = dict(study=self.study, plan=self.plan, binary=PROBE, cases=cases)
        return (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")

    def verify(self, out, pin):
        _inventory(out, [*self.names, "receipt.json"])
        receipt = _read(out / "receipt.json")
        if _digest(receipt) != pin:
            raise ValueError("receipt digest mismatch")
        if receipt != self.review(out):
            raise ValueError("reconstructed receipt differs")
        return json.loads(receipt)

    def capture(self, program, out):
        image = _read(program)
        if _digest(image) != PROBE:
            raise ValueError("wrong executable digest")
        out.mkdir(mode=0o700)
        with tempfile.TemporaryDirectory(dir=out) as private:
            probe = Path(private).resolve() / "probe"
            probe.write_bytes(image)
            probe.chmod(0o500)
            for name in self.names:
                folder = out / name
                folder.mkdir()
                raw = self.request(name)
                (folder / "request").write_bytes(raw)
                try:
                    result = subprocess.run([probe], input=raw, capture_output=True, timeout=10)
                except subprocess.TimeoutExpired as error:
                    _record(folder, error)
                    raise
                _record(folder, result)
        _inventory(out, self.names)
        receipt = self.review(out)
        with (out / "receipt.json").open("xb") as target:
            target.write(receipt)
        return _digest(receipt)

    def main(self, description):
        parser = argparse.ArgumentParser(description=description)
        commands = parser.add_subparsers(dest="mode", required=True)
        run = commands.add_parser("capture")
        run.add_argument("program", type=Path)
        run.add_argument("out", type=Path)
        audit = commands.add_parser("verify")
        audit.add_argument("out", type=Path)
        audit.add_argument("pin")
        args = parser.parse_args()
        if args.mode == "capture":
            print(self.capture(args.program, args.out))
        else:
            self.verify(args.out, args.pin)
