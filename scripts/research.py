"""Lightweight evidence integrity checks. Run as python3 -m scripts.research."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re

from scripts.proof_audit import MODULES, MUTATIONS

ROOT = Path(__file__).resolve().parents[1]
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
CUSTOM = ("scientific-research-design", "scientific-experiment-provenance",
          "proof-adversarial-review", "rattle-scientific-verification")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def text(x):
    return isinstance(x, str) and bool(x.strip())


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate JSON key")
    return result


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def skills():
    base = ROOT/".agents"
    require("RATTLE_REV="+PIN in (ROOT/"versions.env").read_text().splitlines(), "refresh pin")
    entries = (base/"upstream.lock").read_text().splitlines()
    require(len(entries) == 7, "missing upstream files")
    for row in entries:
        digest, name = row.split()
        raw = (base/name).read_bytes()
        require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == digest, name)
    for name in (*CUSTOM, "rattle", "antt"):
        body = (base/"skills"/name/"SKILL.md").read_text()
        require(body.startswith("---\nname: "+name+"\ndescription: ") and "\n---\n" in body, name)


def system_id(name):
    # The same complex can occur in multiple panels and in bare PDB lists.
    require(re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9_.-]*/)?[A-Za-z0-9][A-Za-z0-9_.-]*", name),
            "expected [panel/]complex")
    return name.split("/")[-1].casefold()


def design(p):
    for key in ("id", "hypothesis", "rival", "endpoint", "comparison", "analysis",
                "stopping", "multiplicity", "power"):
        require(text(p[key]), key)
    require(p["mode"] in ("exploratory", "confirmatory"), "mode")
    for k in ("systems", "accessed", "seeds"):
        xs = p[k]
        require(isinstance(xs, list) and (xs or k == "accessed"), k)
        for x in xs:
            require(type(x) is int and 0 <= x < 2**64 if k == "seeds" else text(x), k)
        ids = set(xs) if k == "seeds" else set(map(system_id, xs))
        require(len(xs) == len(ids), "duplicates in "+k)
    if p["mode"] == "confirmatory":
        used = set(map(system_id, p["accessed"]))
        require(used.isdisjoint(map(system_id, p["systems"])), "exposed holdout")
        for key in ("dataset", "exposure_ledger", "analysis_script", "reviewed_protocol"):
            require(key in p and text(p[key]) and re.fullmatch("[0-9a-f]{64}", p[key]), key)
    elif "dataset" in p:
        require(re.fullmatch("[0-9a-f]{64}", p["dataset"]), "dataset")
    require(p["failure"] == "count-as-miss" and p["unit"] == "system", "paired redocking policy")
    require(type(p["margin_pp"]) in (int, float) and p["margin_pp"] == 0, "zero loss margin")
    require(type(p["alpha"]) in (int, float) and 0 < p["alpha"] <= .05, "alpha")


def pairs(plan, rows):
    """Check the predeclared outcomes ledger, without estimating significance."""
    design(plan)
    arms = ("reference", "candidate")
    expected = {(a, x, s) for a in arms for x in plan["systems"] for s in plan["seeds"]}
    hits = Counter()
    status = {a: Counter() for a in arms}
    for row in rows:
        arm, system, seed = row["arm"], row["system"], row["seed"]
        key = (arm, system, seed)
        require(type(seed) is int and key in expected, "duplicate or unexpected trial")
        expected.remove(key)
        require(row["status"] in ("ok", "failed", "timeout", "missing"), "status")
        require(type(row["hit"]) is bool and (row["status"] == "ok" or not row["hit"]),
                "invalid success")
        status[arm][row["status"]] += 1
        hits[arm] += row["hit"]
    require(not expected, f"missing {len(expected)} trials")
    n = len(plan["systems"])*len(plan["seeds"])
    return dict(hits={a: (hits[a], n) for a in arms}, status=status,
                complete=all(status[a]["ok"] == n for a in arms))


def checked_pairs(plan, digest, path, ledger_digest):
    require(sha(path) == ledger_digest, "ledger changed")
    ledger = read(path)
    require(ledger["plan_sha256"] == digest and ledger["endpoint"] == plan["endpoint"],
            "wrong plan or endpoint")
    return pairs(plan, ledger["rows"])


def inventory(root):
    require(root.is_dir() and not root.is_symlink(), "expected an unlinked run directory")
    result = {}

    def visit(folder):
        # Propagate directory read errors instead of silently omitting artifacts.
        for path in sorted(folder.iterdir()):
            require(not path.is_symlink(), "symlink "+str(path))
            if path.is_dir():
                visit(path)
            else:
                require(path.is_file(), "special file")
                if path != root/"receipt.json":
                    result[path.relative_to(root).as_posix()] = sha(path)

    visit(root)
    return result


def _utc(value):
    require(text(value) and datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo == timezone.utc,
            "expected a UTC timestamp")


def _execution(root, files, command, code):
    require({"run.json", "plan.json"} <= files.keys(), "missing run or plan")
    for folder in ("input", "output", "log"):
        require(any(name.startswith(folder + "/") for name in files), "missing files under "+folder)
    require(text(command) and type(code) is int, "execution metadata")
    plan = read(root/"plan.json")
    design(plan)
    run = read(root/"run.json")
    require(isinstance(run, dict) and run.get("arm") in ("reference", "candidate"), "run arm")
    require(text(run.get("revision")) and re.fullmatch("[0-9a-f]{40}", run["revision"]), "source revision")
    for key in ("binary", "compiler", "dataset"):
        require(text(run.get(key)) and re.fullmatch("[0-9a-f]{64}", run[key]), "missing digest "+key)
    _utc(run.get("started_utc"))
    require(text(run.get("hardware")) and text(run.get("environment")), "run environment")
    require(type(run.get("dirty")) is bool and (not run["dirty"] or "source.patch" in files),
            "archive source.patch for a dirty tree")
    require(type(run.get("exit_code")) is int and run["exit_code"] == code, "exit code mismatch")
    path = run.get("runner_manifest")
    require(text(path) and path.startswith("input/") and path in files, "missing original job manifest")
    if "dataset" in plan or plan["mode"] == "confirmatory":
        require(plan.get("dataset") == run["dataset"], "unplanned dataset")
    require(any(digest == run["dataset"] and name.startswith("input/") and name != path
                for name, digest in files.items()), "missing dataset manifest")
    job = read(root/path)
    require(isinstance(job, dict) and job.get("plan_sha256") == files["plan.json"], "runner plan")
    require(job.get("systems") == plan["systems"] and job.get("seeds") == plan["seeds"]
            and all(type(seed) is int for seed in job["seeds"]), "runner systems or seeds")
    for key in ("arm", "binary", "compiler", "dataset", "hardware", "environment", "started_utc", "exit_code"):
        require(type(job.get(key)) is type(run[key]) and job[key] == run[key], "runner mismatch "+key)
    return run


def seal(root, plan_digest, command, code):
    files = inventory(root)
    require(files.get("plan.json") == plan_digest, "plan changed")
    run = _execution(root, files, command, code)
    receipt = dict(schema=1, sealed=datetime.now(timezone.utc).isoformat(), files=files,
                   revision=run["revision"], dirty=run["dirty"],
                   host_platform=platform.platform(), command=command, exit_code=code)
    with (root/"receipt.json").open("x") as out:
        json.dump(receipt, out, sort_keys=True, indent=2)
    return sha(root/"receipt.json")


def verify(root, digest):
    receipt = root/"receipt.json"
    require(not receipt.is_symlink() and receipt.is_file(), "missing or linked receipt")
    raw = receipt.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "receipt digest")
    record = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(record, dict) and type(record.get("schema")) is int and record["schema"] == 1
            and text(record.get("host_platform")), "invalid receipt")
    _utc(record.get("sealed"))
    files = inventory(root)
    require(files == record.get("files"), "artifact inventory changed")
    run = _execution(root, files, record.get("command"), record.get("exit_code"))
    require(record.get("revision") == run["revision"] and record.get("dirty") is run["dirty"],
            "receipt source mismatch")


def rejections(rows, expected):
    from scripts.proof_audit import SEMANTIC_KINDS

    identity = ("module", "rejected", "before", "after")
    observed = []
    for r in rows:
        require(set(r) == {*identity, "kind", "finding"} and all(text(v) for v in r.values())
                and r["before"] != r["after"], "mutation diagnosis")
        require(r["kind"] in SEMANTIC_KINDS,
                f"unreviewed rejection {r['module']}.{r['rejected']}: {r['kind']}")
        observed.append(tuple(r[k] for k in identity))
    require(expected and Counter(observed) == Counter(expected),
            f"mutation identities mismatch: {len(observed)} recorded vs {len(expected)} expected")


def audit(report):
    require(set(report) == {"modules", "mutations"}, "proof report fields")
    require(set(report["modules"]) == set(MODULES), "module set")
    rejections(report["mutations"], MUTATIONS)
    fields = {"kernel", "verdict", "sources", "declarations", "checked_modules",
              "native_operations", "native_items", "clean", "assumed"}
    # The pinned checker reports every operation exposed by the nat extension.
    # All five projects use it, so a claim of a clean (extension-free) run is inconsistent.
    operators = ("◌+◌ ◌*◌ ◌-◌ ◌/◌ ◌%◌ compare ◌^◌ min max bit_and bit_or bit_xor "
                 "shift_left shift_right log2").split()
    native = Counter("Prim.Native.Nat." + op for op in operators)
    kernels = set()
    for name, folder in MODULES.items():
        m = report["modules"][name]
        require(set(m) == fields, "proof module fields " + name)
        require(m["verdict"] == "accepted" and m["assumed"] == [], "proof verdict " + name)
        require(all(type(m[k]) is int and m[k] > 0
                    for k in ("declarations", "checked_modules", "native_items")), "proof counts " + name)
        require(m["clean"] is False and isinstance(m["native_operations"], list)
                and Counter(m["native_operations"]) == native, "native trust " + name)
        require(re.fullmatch(r"src-[0-9a-f]{64}\.bid-[0-9a-f]{16,}", m["kernel"]), "kernel ID " + name)
        kernels.add(m["kernel"])
        paths = [ROOT/name/"antt-project.json", *(ROOT/name/folder).rglob("*.antt")]
        if name == "roundoff":
            paths.append(ROOT/name/"core-spec/antt-project.json")
        require(m["sources"] == {str(p.relative_to(ROOT)): sha(p) for p in paths}, "source drift "+name)
    require(len(kernels) == 1, "mixed AnTT kernel builds")
    return len(MUTATIONS)


def panel(folder, report):
    """Check the two reviewed 69-site archives, without replaying the raw CPU samples."""
    # Each reviewed edges.json binds both the 67-site baseline and the build plan.
    reviewed = {
        "22c31bc040d12387b50c028974ed04bf41207d24":
            "bff1a975ef2297afc7252583d5dfc5a1c29c4d8b1fe66ca9b3e8e5cd327d0275",
        "0ffef7dbe293fb47299cdacef5a654dd1c256ce0":
            "5c746bc30a62c4ed81cfdd410715f61a4b23e244357f251ddd91ef387b01076d",
    }

    def pinned(name, digest):
        raw = (folder/name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, "unreviewed " + name)
        return json.loads(raw, object_pairs_hook=unique)

    build = read(folder/"build.json")
    revision = build["source"]
    require(revision in reviewed and folder.name == "native-" + revision[:7], "capture identity")
    recorded = pinned("edges.json", reviewed[revision])
    require(json.dumps(report, sort_keys=True, allow_nan=False) == json.dumps(recorded, sort_keys=True),
            "report differs from reviewed edges.json")
    prior = pinned("contacts.json", report["baseline"])
    plan = pinned("axes-plan.json", report["plan"])
    require(plan["build"] == build and prior["plan"] == report["plan"], "build plan")
    require(sha(folder/"index.json") == plan["index"]
            and sha(folder/"control-index.json") == build["control"], "capture index")
    require(all(type(x) is int and x == 1 for x in build["rejected"].values())
            and set(build["rejected"]) == {"argument_two", "derivative", "energy"}, "Gaussian mutants")
    require(report["schema"] == "contact-edges-v1" and prior["schema"] == "contact-arithmetic-v1"
            and report["cpu"] == prior["cpu"] == 2 and build["toolchain"] == PIN, "panel or pin")
    require(report["binary"] == prior["binary"] == build["binary"], "binary")
    require(set(report["systems"]) == set(prior["systems"]) == {"1G9V", "1S19", "2BSM"}, "incomplete panel")
    edge = "physics::contact_edges"
    streams = set()
    pooled = Counter()
    for name, row in [*report["systems"].items(), ("pooled", report["pooled"])]:
        counts = row["counts"]
        require(set(counts) == {"ambiguous", "unknown", "unverified", "verified"}, name)
        require(all(type(n) is int and n >= 0 for n in counts.values()), name)
        v, n = counts["verified"], sum(counts.values())
        require(n > 0 and n == row["total_samples"] and v == row["verified_samples"]
                and row["coverage"] == v/n, name+" denominator")
        if name == "pooled":
            require(dict(pooled) == counts, "pool mismatch")
        else:
            base = prior["systems"][name]
            require(row["raw"] == base["raw"] and row["raw"] not in streams, "raw stream " + name)
            streams.add(row["raw"])
            require(n == base["total_samples"] and row["frequency_hz"] == base["frequency_hz"] == 997,
                    "baseline denominator " + name)
            extra = row["operations"][edge]
            require(set(extra) == {"inner", "outer"}
                    and all(type(x) is int and x >= 0 for x in extra.values()), "edge operations " + name)
            added = sum(extra.values())
            require(row["operations"] == {**base["operations"], edge: extra}
                    and row["by_symbol"] == {**base["by_symbol"], edge: added}
                    and sum(row["by_symbol"].values()) == v, "attribution " + name)
            require(v == base["verified_samples"] + added
                    and counts == dict(base["counts"], verified=v,
                                       ambiguous=base["counts"]["ambiguous"] - added),
                    "edge accounting " + name)
            pooled.update(counts)
    return v, n


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    sub.add_parser("skills")
    pairing = sub.add_parser("pairs")
    pairing.add_argument("plan", type=Path)
    pairing.add_argument("digest")
    pairing.add_argument("ledger", type=Path)
    pairing.add_argument("ledger_digest")
    for key in ("plan", "seal", "verify", "audit", "panel"):
        cmd = sub.add_parser(key)
        cmd.add_argument("path", type=Path)
        if key in ("seal", "verify"):
            cmd.add_argument("digest", help="separately pinned plan (seal) or receipt (verify) SHA-256")
        if key == "seal":
            cmd.add_argument("--command", required=True)
            cmd.add_argument("--exit-code", type=int, required=True)
    args = cli.parse_args()
    if args.action == "skills":
        skills()
        print("Six skill entry points and pinned upstream blobs checked")
    elif args.action == "plan":
        design(read(args.path))
        print(sha(args.path))
    elif args.action == "pairs":
        require(sha(args.plan) == args.digest, "changed plan")
        print(json.dumps(checked_pairs(read(args.plan), args.digest, args.ledger, args.ledger_digest)))
    elif args.action == "seal":
        print(seal(args.path, args.digest, args.command, args.exit_code))
    elif args.action == "verify":
        verify(args.path, args.digest)
        print("File inventory matches. Recorded exit code:", read(args.path/"receipt.json")["exit_code"])
    elif args.action == "audit":
        print("Source-bound mutation records:", audit(read(args.path)))
    elif args.action == "panel":
        v, n = panel(args.path, read(args.path/"edges.json"))
        print(f"Recorded native CPU share {v}/{n} = {v/n:.2%}. Scientific coverage separate.")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, TypeError, OSError) as error:
        raise SystemExit(f"Research evidence check failed: {error}") from error
