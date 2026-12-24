"""Replay crystal poses with the grid. Compare with the saved direct-scan scores."""

import argparse
from collections import Counter
import io
import json
import math
from pathlib import Path
import subprocess

from bench.compare_fixed import FIELDS, crystal_xyz
from bench.corpus import archive, DOCK
from bench.run import digest, save
from ud2.dms import load
from ud2.protocol import write_batch


def run(args):
    manifest = args.corpus / "evaluation.json"
    scan = json.loads(args.direct.read_text())
    source = json.loads(manifest.read_text())
    keys = {k for k in source["systems"] if k.split("/")[0] in DOCK}
    if (scan["manifest"] != digest(manifest) or source["errors"] or scan["errors"]
            or not keys or keys != scan["cases"].keys()):
        raise ValueError("different or incomplete inputs")
    counts = Counter()
    with archive(args.archive) as z:
        for key in sorted(keys):
            spec = source["systems"][key]
            root = args.corpus / "inputs" / key
            for kind in ("ligand", "receptor"):
                if digest(root / f"{kind}.dms") != spec[kind]:
                    raise ValueError(f"input changed in {key}")
            (lig,) = load(root / "ligand.dms")
            (rec,) = load(root / "receptor.dms", receptor=True)
            buf = io.StringIO()
            write_batch(buf, spec["grid"], rec, [lig], angular=scan["angular"],
                        selected={lig.key: [crystal_xyz(z, spec)]})
            output = subprocess.run([args.scorer], input=buf.getvalue(), text=True,
                                    capture_output=True, check=True, timeout=60)
            x = list(map(float, output.stdout.split()))
            direct = scan["cases"][key]
            expected = direct["topology"] + [direct["observed"][name] for name in FIELDS]
            if len(x) != 16 or not all(map(math.isfinite, x)) or x[:-2] != expected:
                raise ValueError(f"grid disagrees with direct scan for {key}: {x} vs {expected}")
            if any(abs(v - direct["observed"]["vina_pose_inter"]) > 1e-9 for v in x[-2:]):
                raise ValueError(f"decomposition mismatch in {key}")
            counts[key.split("/")[0]] += 1
    save(dict(grid=digest(args.scorer), direct=digest(args.direct), build=args.build,
              input_manifest=digest(manifest), identical=dict(counts), fields=FIELDS), args.output)
    print(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("direct", type=Path)
    parser.add_argument("scorer", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--build", choices=["rustc-development", "rattle"], required=True)
    run(parser.parse_args())
