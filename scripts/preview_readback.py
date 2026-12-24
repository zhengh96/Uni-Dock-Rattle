"""Read a closed release-programs build. Never execute a command or binary from it."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import stat
import sys


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import coverage_samples as bazel_log
from scripts import preview_build_input as source


PROFILE = "release-programs"
LIBRARIES = ("//gaussian:gaussian", "//kernel:contact", "//physics:physics")
PROGRAMS = tuple(t for t in source.TARGETS[PROFILE] if t not in LIBRARIES)
HEADER = {"worker.sh", "ready", "preflight.log", "preflight.exit", "launcher.log",
          "worker-status", "build.json", "command.json"}
RECORDS = {"manifest.json", "actions.json", "compile.log", "hashes.json", "dependency-inputs.sha256"}
RATTLE_LIBRARY = re.compile(r"bazel-out/[\w.+-]+/bin/external/rattle\+/library/"
                            r"(access|alloc|core|global|heap|os|std)/\1\.(?:rtb|theorem|contracts)")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _read(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, f"linked or special file {path.name}")
    return path.read_bytes()


def _checksums(raw):
    files = {}
    for line in raw.decode().splitlines():
        token, sep, name = line.partition("  ")
        require(sep and re.fullmatch("[0-9a-f]{64}", token) and name not in files and
                (name in HEADER or re.fullmatch(r"(?:records|control/(?:scripts|bench))/[A-Za-z0-9_][.\w-]*", name)),
                "invalid or duplicate receipt path")
        files[name] = token
    return files


def _inventory(root, receipt):
    raw = _read(root / "sha256sums")
    require(sha256(raw).hexdigest() == receipt, "wrong build receipt")
    files = _checksums(raw)
    require(HEADER <= files.keys(), "missing completion evidence")
    for directory in ("records", "control"):
        base = root / directory
        if not base.exists() and not base.is_symlink() and directory == "control":
            continue
        require(base.is_dir() and not base.is_symlink(), "invalid receipt directory")
        for path in base.rglob("*"):
            require(not path.is_symlink() and (path.is_dir() or str(path.relative_to(root)) in files),
                    "linked or unlisted evidence")
    for name, token in files.items():
        require(sha256(_read(root / name)).hexdigest() == token, f"changed {name}")
    return files


def _command(info, finished, status, revision, manifest, compiler, bazel):
    require((info["source"], info["manifest"], info["compiler"], info["bazel"]) ==
            (revision, manifest, compiler, bazel), "different source, manifest, compiler or Bazel")
    require(type(finished["returncode"]) is int and finished["returncode"] == 0, "build did not succeed")
    started = datetime.fromisoformat(info["started"])
    ended = datetime.fromisoformat(finished["finished"])
    code, stamp = status.split()
    require(code == "0" and started.tzinfo and ended.tzinfo and started <= ended and stamp.endswith("Z")
            and ended.replace(microsecond=0) <= datetime.fromisoformat(stamp).astimezone(timezone.utc),
            "failed worker or invalid times")
    # Paths here describe the original host. Never resolve them on the reader.
    cwd, args = Path(info["cwd"]), info["command"]
    base = cwd.parent
    targets = source.TARGETS[PROFILE]
    require(cwd.is_absolute() and cwd.name == "project" and ".." not in cwd.parts
            and args[:3] == [str(base/"bin/bazel"), "--batch", "--ignore_all_rc_files"]
            and args[-len(targets):] == targets, "different workspace or targets")
    startup = {"--host_jvm_args=-Xmx700m", "--host_jvm_args=-XX:ActiveProcessorCount=1",
               f"--host_jvm_args=-Djava.io.tmpdir={base}/tmp", f"--host_jvm_args=-Duser.home={base}/home",
               f"--output_user_root={base}/bazel-user", f"--output_base={base}/bazel-output"}
    required = {"--@rules_rust//rust/toolchain/channel=nightly", "--define=checked=off",
                "--sandbox_default_allow_network=false", "--repository_disable_download",
                "--@rattle//bazel:rattle=@rattle//:bootstrapped",
                f"--execution_log_json_file={base}/records/actions.json"}
    optional = {"--jobs=1", "--color=no", "--symlink_prefix=/", "--incompatible_strict_action_env",
                "--local_resources=memory=8500", "--keep_going", f"--repository_cache={base}/repository/v1",
                f"--distdir={base}/distdir"}
    split = args.index("build")
    flags = args[split+1:-len(targets)]
    require(len(set(args)) == len(args) and set(args[3:split]) <= startup
            and required <= set(flags) <= required | optional, "unexpected Bazel options")


def _program_steps(raw, compiler, hashes, *, libraries=LIBRARIES, programs=PROGRAMS):
    # The shared action reader retains library bodies, not program bodies
    # or the final copy. Check those actions and the program source arguments.
    result = {}
    text, index = raw.decode(), 0
    while index < len(text):
        if text[index].isspace():
            index += 1
            continue
        action, index = bazel_log._JSON.raw_decode(text, index)
        label = action.get("targetLabel", "").removeprefix("@@")
        kind = action["mnemonic"]
        if label in libraries + programs and kind in {"RattleBodies", "RattleContracts", "RattleTheorem"}:
            package = label[2:].split(":")[0]
            for item in action["inputs"]:
                path = item["path"]
                if path.startswith(package + "/"):
                    require(path in hashes and item.get("digest", {}).get("hash") == hashes[path],
                            f"wrong source for {label} {kind}")
        if label not in programs or kind not in {"RattleBodies", "RattleTheorem", "RattlePublish"}:
            continue
        key = label, kind
        require(key not in result and action.get("cacheHit") is False and action.get("status") == ""
                and type(action.get("exitCode")) is int and action["exitCode"] == 0, f"bad {key}")
        inputs = bazel_log._files(action["inputs"])
        outputs = bazel_log._files(action["actualOutputs"])
        args = action["commandArgs"]
        if kind == "RattlePublish":
            require(len(args) == 6 and args[:4] == ["/bin/bash", "-c", 'cp "$1" "$2"', ""]
                    and args[4] == args[5] + ".verdict", "unexpected publication")
            required = (args[4],)
        else:
            require(args[1] == kind[6:].lower() and (args[0], compiler) in inputs
                    and sum(f["path"] == args[0] and f.get("isTool") is True for f in action["inputs"]) == 1
                    and len(action["inputs"]) == len({f["path"] for f in action["inputs"]}),
                    f"unbound compiler or input for {key}")
            bazel_log._action_key(label, kind, args)
            inputs, outputs = bazel_log._bound_files(label, kind, args, inputs, outputs)
            options, positional = bazel_log._arguments(args)
            package = label[2:].split(":")[0]
            require(positional == [package + "/src/main.rt"], f"wrong main for {label}")
            required = options.get("--contracts", [])
            require(len(set(required)) == len(required) and set(required) <= {p for p, _ in inputs},
                    f"invalid contract arguments for {label}")
        result[key] = inputs, outputs, required
    return result


def graph(raw, compiler, hashes):
    direct = {"pair_probe": "gaussian", "probe": "kernel"}
    links = {t: direct.get(t[2:].split(":")[0], "physics") for t in PROGRAMS}
    return _graph(raw, compiler, hashes, links)


def _graph(raw, compiler, hashes, links, *, extra_physics=()):
    """Each program consumes one direct library and its transitive dependencies."""
    libraries = LIBRARIES + extra_physics
    actions = bazel_log._actions(raw, compiler=compiler, extra_libraries=extra_physics)
    programs = _program_steps(raw, compiler, hashes, libraries=libraries, programs=tuple(links))
    products, libs = {}, {}

    def step(kind, suffix, deps, folder=None, *, save=True):
        key = (label, "Rattle" + kind)
        if key in programs:
            inputs, outputs, options = programs[key]
            require(all(p in options for p, _ in deps), f"unused dependency for {key}")
        else:
            require(label in libraries or kind == "Verdict", f"missing program action {key}")
            inputs, outputs = actions.get(key, (set(), set()))
        name = label[2:].replace(":", "/") + suffix
        require(len(outputs) == 1 and deps <= inputs, f"disconnected {name}")
        for path, _ in inputs - deps:
            if path.endswith((".rtb", ".contracts", ".typing", ".theorem", ".verdict")):
                require(RATTLE_LIBRARY.fullmatch(path), f"unexpected dependency for {name}")
        result, = outputs
        require(re.fullmatch(r"bazel-out/[\w.+-]+/bin/" + re.escape(name), result[0]),
                f"incorrect action output {name}")
        if folder:
            prefix = package + "/" + folder + "/"
            expected = {(p, h) for p, h in hashes.items() if p.startswith(prefix)}
            require(expected and expected == {(p, h) for p, h in inputs if p.startswith(prefix)},
                    f"wrong {folder} for {name}")
        if save:
            products[name] = result[1]
        return result

    for label in libraries:
        package = label[2:].split(":")[0]
        upstream = ("gaussian", "kernel") if label.endswith(":physics") else ()
        deps = {libs[k][0] for k in upstream}
        sources = {(p, h) for p, h in hashes.items() if p.startswith(package + "/src/")}
        body = step("Bodies", ".rtb", set(), "src")
        contract = step("Contracts", ".contracts", sources | deps, "specs")
        theorem = step("Theorem", ".theorem", sources | deps | {contract}, "proofs")
        typing = step("Typing", ".typing", deps | {theorem})
        libs[package] = contract, {body, typing}.union(*(libs[k][1] for k in upstream))
    for label, direct in links.items():
        package = label[2:].split(":")[0]
        contract, deps = libs[direct]
        body = step("Bodies", ".rtb", set(), "src", save=False)
        theorem = step("Theorem", ".theorem", {contract}, "src", save=False)
        verdict = step("Verdict", ".verdict", deps | {body, theorem})
        published = step("Publish", "", {verdict})
        require(published == (verdict[0].removesuffix(".verdict"), verdict[1]), "changed publication")
    return products


def readback(root, *, revision, manifest, compiler, bazel, receipt):
    require(not root.is_symlink() and re.fullmatch("[0-9a-f]{40}", revision) and
            all(re.fullmatch("[0-9a-f]{64}", h) for h in (manifest, compiler, bazel, receipt)),
            "expected a real directory and independent digests")
    require(_read(root/"exit") == f"0 {revision} {manifest} {receipt}\n".encode(), "wrong final exit")
    inventory = _inventory(root, receipt)

    def bound(name):
        data = _read(root / name)
        require(sha256(data).hexdigest() == inventory.get(name), f"unbound {name}")
        return data

    expected = {p: h for p, h in inventory.items() if p == "worker.sh" or p.startswith("control/")}
    require(_checksums(bound("ready")) == expected, "worker or helpers changed after preflight")
    lines = bound("records/compile.log").splitlines()
    require(bound("preflight.exit") == b"0\n"
            and sum(s.startswith(b"INFO: Build completed successfully,") for s in lines) == 1
            and not any(s.startswith(b"ERROR:") or b"Build did NOT complete successfully" in s for s in lines),
            "missing positive preflight or build log")
    _command(bazel_log._JSON.decode(bound("command.json").decode().strip()),
             bazel_log._JSON.decode(bound("build.json").decode().strip()),
             bound("worker-status").decode(), revision, manifest, compiler, bazel)
    _, raw = source._snapshot(root/"project", PROFILE, closed=True)
    require(sha256(raw).hexdigest() == manifest and raw == bound("records/manifest.json"),
            "different build inputs")
    products = graph(bound("records/actions.json"), compiler, json.loads(raw)["sha256"])
    require(products == bazel_log._JSON.decode(bound("records/hashes.json").decode().strip()),
            "wrong artifact inventory")
    records = {p.removeprefix("records/") for p in inventory if p.startswith("records/")}
    require(records - {"MODULE.bazel.lock"} == RECORDS | {Path(p).name for p in products},
            "incomplete or extra records")
    for path, token in products.items():
        name = "records/" + Path(path).name
        require(inventory[name] == token and token != sha256(b"").hexdigest(), f"wrong bytes for {path}")
        if "." not in Path(path).name:
            bazel_log._executable_segments(bound(name))
    return dict(schema="preview-readback-v1", qualified=False, revision=revision, manifest=manifest,
                compiler=compiler, bazel=bazel, receipt=receipt, worker=inventory["worker.sh"],
                actions=inventory["records/actions.json"], programs=len(PROGRAMS),
                artifacts=len(products), dock=products["dock/dock"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    for option in ("revision", "manifest", "compiler", "bazel", "receipt"):
        parser.add_argument("--" + option, required=True)
    print(json.dumps(readback(**vars(parser.parse_args())), sort_keys=True))
