"""Static checks of the source-build recipe. The image build itself runs on a Docker host."""
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
RECIPE = (ROOT / "Dockerfile").read_text()


def test_base_is_pinned_and_platform_fixed():
    stages = re.findall(r"^FROM (?:--platform=linux/amd64 )?(\S+) AS (\S+)$", RECIPE, re.M)
    assert len(stages) == len(re.findall(r"^FROM ", RECIPE, re.M))
    names = [name for _, name in stages]
    images = [base for base, _ in stages if base not in names]
    assert len(images) == 2 and all(re.fullmatch(r"[a-z0-9./_-]+@sha256:[0-9a-f]{64}", b) for b in images)
    assert all(f"--platform=linux/amd64 {b} AS" in RECIPE for b in images)


def stage(name):
    return re.split(r"^FROM ", RECIPE.split(f" AS {name}\n", 1)[1], maxsplit=1, flags=re.M)[0]


def test_rattle_source_is_a_retried_download_or_a_supplied_archive():
    versions = dict(line.split("=", 1) for line in (ROOT / "versions.env").read_text().splitlines())
    assert "git clone" not in RECIPE
    fetch = stage("rattle-source")
    # 默认仍是规范源；RATTLE_URL 只是可选的传输镜像，取不到值时退回规范地址
    assert re.search(r"^ARG RATTLE_URL$", fetch, re.M)
    assert '"${RATTLE_URL:-https://codeload.github.com/anthropics/rattle/tar.gz/$RATTLE_REV}"' in fetch
    assert "--retry-all-errors" in fetch and re.search(r"for attempt in [0-9 ]+; do", fetch)
    assert "/rattle.tar.gz" in fetch
    build = stage("build")
    assert "COPY --from=rattle-source /rattle.tar.gz ../rattle.tar.gz" in build
    # 归档内的提交号和 versions.env 一致，解开后的全部文件再对照固定的 Git 清单摘要
    assert 'git get-tar-commit-id < ../rattle.tar)" = "$RATTLE_REV"' in build
    assert "printf '%s\\n' \"$RATTLE_REV\" > ../toolchain/.revision" in build
    assert build.index("get-tar-commit-id") < build.index("JOBS=$JOBS scripts/bootstrap.sh")
    assert versions["RATTLE_REV"] == "3237c1496bb7566637d2bacf51c67d8c984d4e56"


def test_rattle_inventory_pin_is_the_reviewed_full_tree():
    from containers.toolchain import export

    pin, = re.findall(r"^ARG RATTLE_SOURCE_SHA256=([0-9a-f]{64})$", stage("build"), re.M)
    assert pin in export.INVENTORIES
    assert f"| Full Git tree | 59,151 | `{pin}` |" in (ROOT / "docs/native-identity.md").read_text()


def test_project_pin_is_supplied_by_the_builder():
    assert re.search(r"^ARG UNIDOCK_SOURCE_SHA256$", stage("build"), re.M)
    assert "--build-arg UNIDOCK_SOURCE_SHA256=" in (ROOT / "README.md").read_text()


def test_bootstrap_survives_a_source_change_or_failed_engine_build():
    build = stage("build")
    bootstrap = build.index("JOBS=$JOBS scripts/bootstrap.sh")
    checked = stage("checked")
    assert checked.index("COPY . .") < checked.index("ARG UNIDOCK_SOURCE_SHA256") < checked.index("scripts/native_identity.py .")
    project = build.index("COPY --from=checked /src/engine/ ./")
    assert bootstrap < project < build.index("ARG UNIDOCK_SOURCE_SHA256")
    assert "COPY . ." not in build
    assert "COPY --from=checked /src/engine/versions.env ./" in build[:bootstrap]
    assert "COPY --from=checked /src/engine/scripts/bootstrap.sh /src/engine/scripts/native_identity.py scripts/" in build[:bootstrap]
    assert "WORKDIR /src/engine" in build[bootstrap:project]
    assert project < build.index("scripts/native_identity.py .\n") < build.index("scripts.native_pair")


def test_bazel_is_pinned_before_the_slow_bootstrap():
    build = stage("build").split("JOBS=$JOBS scripts/bootstrap.sh")[0]
    assert 'proto="=https"' in build and '[ -z "${BAZEL_URL:-}" ] || proto="=http,https"' in build
    assert 'curl --proto "$proto"' in build
    assert (ROOT / ".bazelversion").read_text().strip() == "9.3.1"
    assert "https://releases.bazel.build/9.3.1/release/bazel-9.3.1-linux-x86_64" in build
    assert "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c  /usr/local/bin/bazel" in build


def test_bootstrap_has_the_python3_command_in_its_own_layer():
    # The Ubuntu build image provides python3.12 but no python3 alias.
    before = stage("build").split("JOBS=$JOBS scripts/bootstrap.sh")[0].rsplit("\nRUN ", 1)[1]
    assert before.index("python3.12 -m venv --without-pip .bootstrap") < before.index("source .bootstrap/bin/activate")


def test_reuses_the_documented_native_build():
    # 与 README 原生构建相同的命令，现有原生证据覆盖这些步骤
    for step in ("python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r bench/requirements.lock",
                 "scripts/bootstrap.sh",
                 "python -B -m scripts.native_pair --release build/release"):
        assert step in RECIPE, step
    assert RECIPE.index("scripts/bootstrap.sh") < RECIPE.index("scripts.native_pair")


def test_runtime_stage_copies_only_the_package():
    runtime = RECIPE.split("AS runtime", 1)[1]
    copies = [line for line in runtime.splitlines() if line.startswith(("COPY", "ADD"))]
    # 除了发布包，只额外复制运行时锁定文件，安装后删除
    assert copies == ["COPY --from=build /src/engine/build/release/ /opt/udr/",
                      "COPY --from=build /src/engine/requirements.lock /tmp/requirements.lock"]
    assert "&& rm /tmp/requirements.lock" in runtime
    assert re.search(r"^USER [0-9]+:[0-9]+$", runtime, re.M)
    assert 'ENTRYPOINT ["python3", "-IB", "/opt/udr/bin/ud2"]' in runtime


def test_runtime_image_carries_the_license_texts():
    # build/release is written by scripts/stage.py, which copies these texts.
    from scripts import stage

    assert stage.RIGHTS == ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES")
    ignored = (ROOT / ".dockerignore").read_text().split()
    for name in stage.RIGHTS:
        assert (ROOT / name).is_file() and name not in ignored
    assert "python -B -m scripts.native_pair --release build/release" in RECIPE
    assert "COPY --from=build /src/engine/build/release/ /opt/udr/" in RECIPE


def test_context_excludes_local_outputs():
    ignored = (ROOT / ".dockerignore").read_text().split()
    for name in ("build", ".venv", "runs", "**/__pycache__"):
        assert name in ignored
    assert "**" not in ignored and ".git" not in ignored


def test_mirror_cannot_bypass_the_commit_or_tree_pin():
    # 镜像地址只影响下载：构建阶段照常核对内嵌提交号和完整 Git 树清单摘要，且不接受镜像覆盖这两个钉值
    build = stage("build")
    assert "RATTLE_URL" not in build
    assert 'git get-tar-commit-id < ../rattle.tar)" = "$RATTLE_REV"' in build
    assert re.search(r"^ARG RATTLE_SOURCE_SHA256=4215484eac29d29b5894eae9de0b77c035b684dda4b95a0a1e1a2f0fe964d1cd$",
                     build, re.M)
    # bootstrap.sh 先用 RATTLE_SOURCE_SHA256 核对解开的 ../toolchain，再自举
    bootstrap = (ROOT / "scripts/bootstrap.sh").read_text()
    assert "--toolchain --expect-revision \"$RATTLE_REV\"" in bootstrap
    assert bootstrap.index("check_toolchain\n") < bootstrap.index("./bootstrap.sh")
    assert build.index("../toolchain/.revision") < build.index("JOBS=$JOBS scripts/bootstrap.sh")
    readme = (ROOT / "README.md").read_text()
    assert "--build-arg RATTLE_URL=" in readme


def test_commit_check_is_not_a_pipe_under_pipefail():
    # git get-tar-commit-id 读完首个头部就退出，gzip 收到 SIGPIPE；在 pipefail 下这条管道以 141 失败
    build = stage("build")
    assert "pipefail" in RECIPE
    assert "| git get-tar-commit-id" not in RECIPE
    assert 'git get-tar-commit-id < ../rattle.tar' in build


def test_only_a_mirror_may_use_plain_http():
    # 规范源只允许 https；设置了 RATTLE_URL 时才允许 http，字节由构建阶段的两个钉值把关
    fetch = stage("rattle-source")
    assert "--proto '=https'" not in fetch
    assert 'proto="=https"' in fetch and '[ -z "${RATTLE_URL:-}" ] || proto="=http,https"' in fetch
    assert '--proto "$proto"' in fetch
    assert fetch.index('proto="=https"') < fetch.index('--proto "$proto"')
    readme = (ROOT / "README.md").read_text()
    assert "plain HTTP only for an explicit `RATTLE_URL`" in readme


def test_toolchain_pin_is_checked_before_any_dependency_install():
    # 解开的 Rattle 在装任何依赖之前就要对照完整 Git 树清单摘要；不匹配时不应先下载 pip 和 rustup
    build = stage("build")
    check = 'scripts/native_identity.py ../toolchain --toolchain --expect-revision "$RATTLE_REV"'
    assert check in build
    assert build.index("../toolchain/.revision") < build.index(check)
    assert build.index(check) < build.index("python3.12 -m venv .venv")
    assert build.index(check) < build.index("rustup toolchain install")
