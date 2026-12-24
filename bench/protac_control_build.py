"""Relink only the original Python binding against the archived CPU objects."""
import argparse
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import sysconfig

REVISION = "bd2c5a876ac95e2047f53b2faf5c34325614fa6e"
TREE = "036cf56a3212c235068eb2560184fda45666de2e45ecd9e267073507c7456e73"
CLI = "3df4b6115c30e32d81e22fbe359d52af5cffb65965d6b8034474cc3cd597ed56"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def shared_objects(ninja):
    def link(prefix, main):
        matches = [line for line in ninja.splitlines() if line.startswith(prefix)]
        if len(matches) != 1:
            raise ValueError(f"missing or duplicate link step {prefix}")
        objects = [x for x in matches[0].split(" |")[0].split() if x.endswith(".o")]
        if len(set(objects)) != len(objects) or main not in objects:
            raise ValueError(f"wrong object roster {prefix}")
        objects.remove(main)
        return objects

    api = link("build api/python/pipeline.cpython-", "api/python/CMakeFiles/pipeline.dir/pipeline.cpp.o")
    cli = link("build bin/ud2:", "bin/CMakeFiles/ud2.dir/unidock/main.cpp.o")
    if not api or set(api) != set(cli):
        raise ValueError("undeclared difference in CPU objects")
    return api


def copy_source(listing, original, target):
    if digest(listing) != TREE:
        raise ValueError("unexpected upstream input list")
    inputs = {}
    for entry in listing.read_text().splitlines():
        meta, name = entry.split("\t")
        raw = (original/name).read_bytes()
        blob = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if meta != "100644 blob " + blob:
            raise ValueError(f"changed upstream input {name}")
        path = target/name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
        inputs[name] = sha256(raw).hexdigest()
    return inputs


def build(listing, original, baseline, dest):
    import pybind11

    if sys.version_info[:2] != (3, 10) or pybind11.__version__ != "3.0.4":
        raise ValueError("wrong processing environment")
    dest.mkdir()
    source = dest/"source"
    inputs = copy_source(listing, original, source)
    cache = (baseline/"CMakeCache.txt").read_text().splitlines()
    required = {"BUILD_API:BOOL=ON", "CMAKE_BUILD_TYPE:STRING=Release", "USE_CUDA:BOOL=OFF",
                "USE_DOUBLE:BOOL=OFF", "USE_OPENMP:BOOL=ON"}
    if not required.issubset(cache) or digest(baseline/"bin/ud2") != CLI:
        raise ValueError("wrong CPU reference build")
    objects = shared_objects((baseline/"build.ninja").read_text())
    if len(objects) != 53:
        raise ValueError("expected 53 shared objects")
    before = {item: digest(baseline/item) for item in objects}
    engine = source/"unidock/unidock_engine"
    api = engine/"api/python"
    so = api/("pipeline" + sysconfig.get_config_var("EXT_SUFFIX"))
    compiler = [os.environ["CXX"], *shlex.split(os.environ.get("CXXFLAGS", ""))]
    commands = [
        [*compiler, "-O3", "-DNDEBUG", "-std=gnu++17", "-fPIC", "-fvisibility=hidden",
         "-fopenmp", "-DFuncScope=", "-DReal=float", "-DUSE_CUDA=0", "-DUSE_OPENMP=1",
         '-DVERSION_NUMBER="0.4.8"', "-Dpipeline_EXPORTS",
         *("-I"+str(engine/d) for d in ["include", "src", "api", "lib/sqlite3"]),
         "-isystem", sysconfig.get_path("include"), "-isystem", pybind11.get_include(),
         "-c", str(api/"pipeline.cpp"), "-o", "pipeline.o"],
        [*compiler, "-O3", "-DNDEBUG", "-shared", "-o", str(so),
         *(str(baseline/obj) for obj in objects), "pipeline.o",
         "-L"+str(Path(sys.prefix)/"lib"), "-ldl", "-lgomp", "-lpthread"],
    ]
    data = dict(source=REVISION, inputs=inputs, cli=CLI, objects=before, commands=commands,
                cache=digest(baseline/"CMakeCache.txt"), ninja=digest(baseline/"build.ninja"),
                compiler=subprocess.check_output([compiler[0], "--version"], text=True),
                python=sys.version, pybind11=pybind11.__version__, extension=str(so.relative_to(source)))
    (dest/"input.json").write_text(json.dumps(data, sort_keys=True)+"\n")
    with (dest/"build.log").open("w") as log:
        for cmd in commands:
            subprocess.run(cmd, cwd=dest, stdout=log, stderr=log, check=True, timeout=120)
    if before != {item: digest(baseline/item) for item in objects}:
        raise ValueError("CPU objects changed during link")
    data.update(binding=digest(dest/"pipeline.o"), binary=digest(so))
    (dest/"build.json").write_text(json.dumps(data, sort_keys=True)+"\n")
    print(data["binary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("listing", "original", "baseline", "dest"):
        parser.add_argument(key, type=Path)
    a = parser.parse_args()
    build(a.listing, a.original, a.baseline.resolve(), a.dest.resolve())
