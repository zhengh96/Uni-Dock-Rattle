"""Read a classic single Linux/amd64 Docker save tar. Never unpack, load or run."""
import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
import re
import tarfile


class Incomplete(Exception):
    """Only fixed reason codes are safe to report."""


def require(condition, reason):
    if not condition:
        raise Incomplete(reason)


def _object(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), "duplicate_json_key")
    return fields


def _invalid(_):
    raise Incomplete("invalid_json")


def _json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_invalid)


def _hash(stream):
    stream.seek(0)
    digest = file_digest(stream, "sha256").hexdigest()
    stream.seek(0)
    return digest


# Keep the binary scan bounded. Overlap is longer than each pattern.
_MARKERS = {
    "internal_path": (b"/users/", b"/private/var/", b"/workspace/",
                      b"/home/", b"/root/", b"/mnt/", b"/builds/"),
    "internal_project": (b"-rattle-internal",),
    "research_data": (b"inputs-v2/", b"udbench.zip", b"corpora/inputs/", b"$$$$\n",
                      b"@<tripos>molecule"),
    "build_cache": (b"/.cache/bazel", b"/bazel-out/", b"/.cargo/registry/", b"/execroot/"),
    "git": (b"/.git/",),
}
_KEY = re.compile(rb"-----begin [a-z0-9 ]{0,40}private key-----|(?:github_pat_|gh[pousr]_)[a-z0-9_]{20}"
                  rb"|https?://[^/:\s]{1,128}:[^/\s]{1,512}@")
_ASSIGN = re.compile(rb"(?:api[_-]?key|access[_-]?token|password|secret|token)"
                     rb"""['"]?\s{0,32}[:=]""")
_ARG = re.compile(rb"""(?:^|[\s"])arg\s+[a-z_]|(?:^|[\s"])\\?\|[1-9][0-9]*\s+\S+=""")
_PATHS = {
    "git": {".git", ".gitmodules"},
    "build_cache": {".cache", ".cargo", ".rustup", ".ccache", "bazel-bin", "bazel-out",
                    "bazel-testlogs", "bazel-cache", "bazelisk", "cmakefiles"},
    "research_data": {"evidence", "inputs-v2", "evaluation.json", "udbench.zip", "corpora",
                      "astex", "posebusters", "casf2016"},
    "credential": {".ssh", ".aws", ".gnupg", ".netrc", ".apikey", ".env", ".git-credentials",
                   "id_rsa", "id_ed25519", "credentials.json"},
}
_MOLECULE = (".sdf", ".mol", ".mol2", ".pdb", ".pdbqt", ".dms", ".cif", ".mmcif", ".smi")


def _scan(raw, hits, *, metadata=False):
    data = raw.lower()
    if re.search(rb"/[a-z0-9]{0,12}pfs/", data):
        hits.add("internal_path")
    for kind, markers in _MARKERS.items():
        if kind not in hits and any(marker in data for marker in markers):
            hits.add(kind)
    if (any(prefix in data for prefix in (b"-----begin", b"gh", b"http"))
            and _KEY.search(data)):
        hits.add("credential")
    if (any(prefix in data for prefix in (b"key", b"password", b"secret", b"token"))
            and _ASSIGN.search(data)):
        hits.add("credential")
    if metadata and _ARG.search(data):
        hits.add("build_argument")


def _path(name, hits):
    parts = {part.removeprefix(".wh.") for part in name.lower().split("/")}
    for kind, markers in _PATHS.items():
        if parts & markers:
            hits.add(kind)
    stripped = (re.sub(r"\.(?:gz|bz2|xz|zst|zip)$", "", part) for part in parts)
    if any(part.endswith(_MOLECULE) for part in stripped):
        hits.add("research_data")
    if any(part.endswith((".key", ".p12", ".pfx")) for part in parts):
        hits.add("credential")
    _scan(("/" + name).encode(), hits)


def _read(stream, start, size):
    stream.seek(start)
    value = stream.read(size)
    require(len(value) == size, "truncated")
    return value


def _members(archive, size, counts, *, layer):
    """Cover headers, extension records, alignment and EOF. Leave regular data to caller."""
    stream = archive.fileobj
    seen = set()
    end = 0
    for item in archive:
        name = item.name
        require(item.offset == end and item.offset_data - end <= 2**20, "unknown_header")
        root_dir = layer and name == "." and item.isdir()
        require((root_dir or all(s not in ("", ".", "..") for s in name.split("/")))
                and "\\" not in name and name not in seen, "ambiguous_name")
        require(item.type in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE)
                or layer and item.type in (tarfile.SYMTYPE, tarfile.LNKTYPE), "unknown_member")
        require(not item.issparse() and 0 <= item.size and (item.isfile() or item.size == 0),
                "unknown_payload")
        seen.add(name)
        end = item.offset_data + item.size
        pad = -end % 512
        require(end + pad <= size and not any(_read(stream, end, pad)), "bad_padding")
        end += pad
        hits = set()
        _scan(_read(stream, item.offset, item.offset_data - item.offset), hits, metadata=True)
        _path(name, hits)
        if item.linkname:
            _path(item.linkname, hits)
        counts["layer_members" if layer else "archive_members"] += 1
        if layer and name.split("/")[-1].startswith(".wh."):
            counts["whiteouts"] += 1
        yield item, hits
    require(1024 <= size - end <= 2**20 and size % 512 == 0
            and not any(_read(stream, end, size - end)), "unknown_tail")


def _component(name):
    """Path hint only. Never emit an input-derived key."""
    directory = "/" + name.lower()
    for marker in ("/site-packages/", "/dist-packages/"):
        if marker in directory:
            package = directory.split(marker, 1)[1].split("/", 1)[0]
            if package in ("rdkit", "rdkit.libs", "numpy", "numpy.libs", "pil", "pillow.libs", "yaml"):
                return package
            return "other_package"
    return "other"


def _payload(archive, item, counts):
    hits = set()
    kind = "other_file"
    counts["files"] += 1
    counts["bytes"] += item.size
    with archive.extractfile(item) as payload:
        rest = item.size
        overlap = b""
        while rest:
            chunk = payload.read(min(2**20, rest))
            require(chunk, "short_file")
            if rest == item.size and chunk.startswith(b"\x7fELF"):
                kind = "elf"
                counts["elf"] += 1
            data = overlap + chunk
            _scan(data, hits)
            overlap = data[-1024:]
            rest -= len(chunk)
    return kind, hits


def _layer(stream, size, report):
    counts = report["counts"]
    findings, components, locations = Counter(), {}, {}
    with tarfile.open(fileobj=stream, mode="r:") as archive:
        for item, hits in _members(archive, size, counts, layer=True):
            if hits:
                locations.setdefault("header", Counter()).update(hits)
            if item.isfile():
                kind, body = _payload(archive, item, counts)
                if body:
                    locations.setdefault(kind, Counter()).update(body)
                    hits.update(body)
            if hits:
                findings.update(hits)
                components.setdefault(_component(item.name), Counter()).update(hits)
    counts["layers"] += 1
    report["layer_findings"].append(findings)
    report["findings"].update(findings)
    report["layer_components"].append(components)
    report["layer_locations"].append(locations)


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for member in value:
            yield from _strings(member)
    elif isinstance(value, dict):
        for key, member in value.items():
            yield key
            yield from _strings(member)


def _metadata(archive, entries, name):
    require(name in entries, "missing_metadata")
    item, hits = entries.pop(name)
    require(item.isfile() and item.size <= 2**24, "invalid_metadata")
    with archive.extractfile(item) as stream:
        raw = stream.read()
    require(len(raw) == item.size, "short_metadata")
    _scan(raw, hits, metadata=True)
    if name.endswith("/VERSION"):
        require(raw == b"1.0", "unknown_version")
        return
    data = _json(raw)
    decoded = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
    _scan(decoded, hits, metadata=True)
    for text in _strings(data):
        _scan(text.encode(), hits, metadata=True)
    return data


def _inspect(archive, size, pin, report):
    counts, findings = report["counts"], report["findings"]
    entries = {}
    for item, hits in _members(archive, size, counts, layer=False):
        entries[item.name] = item, hits
    # Add metadata findings only once after its contents have been read.
    headers = list(entries.values())
    manifest = _metadata(archive, entries, "manifest.json")
    require(type(manifest) is list and len(manifest) == 1, "image_count")
    image = manifest[0]
    require(type(image) is dict and set(image) == {"Config", "RepoTags", "Layers"}, "manifest")
    config = image["Config"]
    require(config == pin[7:] + ".json" and config in entries, "wrong_image")
    with archive.extractfile(entries[config][0]) as stream:
        require("sha256:" + _hash(stream) == pin, "wrong_image")
    report["config_sha256"] = pin[7:]
    cfg = _metadata(archive, entries, config)
    require(cfg["os"] == "linux" and cfg["architecture"] == "amd64", "platform")
    paths = image["Layers"]
    root = cfg["rootfs"]
    history = cfg["history"]
    require(type(paths) is list and paths and root["type"] == "layers"
            and type(root["diff_ids"]) is list and len(paths) == len(root["diff_ids"])
            and type(history) is list and all(type(h.get("empty_layer", False)) is bool for h in history)
            and sum(not h.get("empty_layer", False) for h in history) == len(paths), "layer_count")
    counts["history"] = len(history)
    report["argument_entries"] = [i for i, h in enumerate(history, 1)
                                  if _ARG.search(h.get("created_by", "").lower().encode())]
    parent = None
    for path, digest in zip(paths, root["diff_ids"]):
        require(re.fullmatch("[0-9a-f]{64}/layer[.]tar", path) and path in entries, "missing_layer")
        folder = path.split("/")[0]
        require(folder in entries and entries.pop(folder)[0].isdir(), "layer_directory")
        _metadata(archive, entries, folder+"/VERSION")
        legacy = _metadata(archive, entries, folder+"/json")
        require(legacy["id"] == folder and legacy.get("parent") == parent, "layer_parent")
        parent = folder
        item, _ = entries.pop(path)
        require(item.isfile(), "layer_type")
        with archive.extractfile(item) as stream:
            actual = _hash(stream)
            require("sha256:" + actual == digest, "layer_digest")
            _layer(stream, item.size, report)
            report["layer_sha256"].append(actual)
    tags = image["RepoTags"]
    if tags or "repositories" in entries:
        require(type(tags) is list and len(tags) == len(set(tags)), "repo_tags")
        expected = {}
        for label in tags:
            repo, _, tag = label.rpartition(":")
            require(repo and tag, "repo_tags")
            expected.setdefault(repo, {})[tag] = parent
        require(_metadata(archive, entries, "repositories") == expected, "repo_mapping")
    else:
        require(tags is None or tags == [], "repo_tags")
    require(not entries, "unmapped_content")
    for _, hits in headers:
        report["metadata_findings"].update(hits)
    findings.update(report["metadata_findings"])


def audit(path, image_id):
    report = dict(status="incomplete", counts=Counter(), findings=Counter(), layer_sha256=[],
                  layer_findings=[], metadata_findings=Counter(), layer_components=[], layer_locations=[])
    try:
        require(re.fullmatch("sha256:[0-9a-f]{64}", image_id), "image_id")
        require(not path.is_symlink() and path.is_file(), "archive_type")
        with path.open("rb") as stream:
            report["archive_sha256"] = _hash(stream)
            size = stream.seek(0, 2)
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r:") as archive:
                _inspect(archive, size, image_id, report)
            require(_hash(stream) == report["archive_sha256"], "archive_changed")
        report["status"] = "blocked" if report["findings"] else "screen_passed"
    except Incomplete as exc:
        report["reason"] = str(exc)
    except (OSError, ValueError, TypeError, AttributeError, IndexError, KeyError, OverflowError,
            RecursionError, tarfile.TarError, EOFError):
        report["reason"] = "unreadable"
    return report


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Incomplete("arguments")


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--image-id", required=True)
    try:
        args = parser.parse_args(argv)
    except Incomplete:
        report = dict(status="incomplete", reason="arguments")
    else:
        report = audit(args.archive, args.image_id)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "screen_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
