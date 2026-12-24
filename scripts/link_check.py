"""Fail on Markdown links to files missing from this tree. Run as python3 -m scripts.link_check."""
from pathlib import Path
import re
import subprocess
import sys

from markdown_it import MarkdownIt


ROOT = Path(__file__).resolve().parents[1]


def targets(text):
    # 用 markdown-it 解析，只看真正的链接和图片，跳过代码块里的方括号
    for token in MarkdownIt().parse(text):
        for child in token.children or ():
            if child.type == "link_open":
                yield child.attrs["href"]
            elif child.type == "image":
                yield child.attrs["src"]


def dead(root, files):
    present = set(files)
    folders = {str(p) for f in files for p in Path(f).parents}
    for name in files:
        if not name.endswith(".md"):
            continue
        for href in targets((root / name).read_text()):
            if re.match(r"[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
                continue
            path = href.split("#", 1)[0]
            resolved = (Path("/") / Path(name).parent / path).resolve().relative_to("/").as_posix()
            if resolved not in present and resolved.rstrip("/") not in folders:
                yield name, href


def main():
    files = subprocess.check_output(["git", "-C", ROOT, "ls-files"], text=True).splitlines()
    broken = list(dead(ROOT, files))
    for name, href in broken:
        print(f"{name}: {href}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
