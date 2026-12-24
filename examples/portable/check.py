"""Read back a portable search against a separately pinned package, without running it."""
import argparse
from pathlib import Path
import runpy
import sys


# Use trusted readers from the same example bundle. Keep the two original
# files unchanged because their bytes are part of the historical receipt.
demo = runpy.run_path(str(Path(__file__).resolve().with_name("run.py")))


def verify(package, result, manifest_sha256, receipt_sha256):
    if package.is_symlink() or result.is_symlink():
        raise ValueError("linked package or result directory")
    package = package.resolve(strict=True)
    result = result.resolve(strict=True)
    if package.is_relative_to(result) or result.is_relative_to(package):
        raise ValueError("keep the package and result separate")
    engine = demo["check_release"](package, manifest_sha256)
    saved = demo["verify"](result, receipt_sha256)
    if saved["manifest"] != manifest_sha256:
        raise ValueError("search names a different package")
    if saved["engine"] != engine:
        raise ValueError("search names a different engine")
    first, second = (result / folder / demo["SDF"] for folder in ("run-1", "run-2"))
    if first.samefile(second):
        raise ValueError("both searches refer to the same file")
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args()
    try:
        saved = verify(**vars(args))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(demo["encode"](saved))


if __name__ == "__main__":
    main()
