"""Insert read-only pose observers in a separate, pinned Rattle build."""
import argparse
from hashlib import sha256
from pathlib import Path

SEARCH = "6e17c5d835acdddc0ee1e4c7d2e90ddb3022ac5a25c2b7d9f25bf29429d886b4"
PIPELINE = "f81c10d604c43e5f6ac79fb06b3fdb4f7eb308f74fb5f0d00d6ba9cf030b1469"


def instrument(source, dest):
    def read(name, pin):
        raw = (source / name).read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError(f"unreviewed trace source {name}")
        return raw.decode()

    search = read("search.rs", SEARCH)
    pipeline = read("pipeline.rs", PIPELINE)

    def before(code, anchor, insertion):
        if code.count(anchor) != 1:
            raise ValueError("ambiguous observation point")
        return code.replace(anchor, insertion + "\n" + anchor)

    for stage, anchor in (
        ("chain", "        let cutoff = crate::rmsd::Cutoff::new"),
        ("cluster", "        if cfg.refine > 0 {"),
        ("refine", "        if let Some(p) = self.inner {"),
        ("pocket", "        let bound = selected.first()"),
        ("pool", "        selected.retain(|s| s.energy <= bound);"),
        ("window", "        Some(selected)"),
    ):
        items = "states" if stage == "chain" else "selected"
        search = before(search, anchor, f'        for (i, s) in {items}.iter().enumerate() {{ '
                        f'trace_snapshot("{stage}", i, s.chain, s.energy, &s.pose.xyz); }}')
    search += Path(__file__).with_name("retention_observer.rs").read_text()

    for stage, anchor in (
        ("rank", "        if output.len() > 1 && limit > 1"),
        ("distinct", "    output.truncate(limit);"),
        ("write", "    output\n}"),
    ):
        indent = "        " if stage == "rank" else "    "
        pipeline = before(pipeline, anchor, indent + 'for (i, s) in output.iter().enumerate() { '
                          f'crate::search::trace_snapshot("{stage}", i, i, '
                          's.pose.score() + s.bias, &s.xyz); }')

    dest.mkdir()
    (dest / "search.rs").write_text(search)
    (dest / "pipeline.rs").write_text(pipeline)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    instrument(args.source, args.dest)
