"""Check the runtime recipe in CI. Real builds run on a Docker host separately."""
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "containers/runtime/Dockerfile"


def test_never_send_a_checkout_as_a_runtime_build_context():
    # The Dockerfile is supplied with -f from outside the exported context.
    assert (RECIPE.parent / "Dockerfile.dockerignore").read_text().strip() == "**"
    recipe = RECIPE.read_text()
    assert not re.search(r"^(ADD|COPY)\s+\.(?:/|\s)", recipe, re.M)
    assert re.search(r"^FROM python@sha256:[0-9a-f]{64} AS base$", recipe, re.M)
    build, runtime = recipe.split("FROM base AS runtime")
    for item in ("--no-index", "--require-hashes", "--only-binary=:all:",
                 "CONTEXT_SHA256", "MANIFEST_SHA256", "sha256sum -c"):
        assert item in build
    assert all(line.startswith("COPY --from=install ") for line in runtime.splitlines()
               if line.startswith("COPY "))
    assert "wheelhouse" not in runtime and "USER 65532:65532" in runtime
    assert 'ENTRYPOINT ["python3", "-IB", "/opt/udr/bin/ud2"]' in runtime


def test_runtime_recipe_preserves_cpu_and_manifest_pins():
    recipe = RECIPE.read_text()
    for field in ("org.opencontainers.image.revision", "org.unidock.manifest.sha256",
                  "org.unidock.context.sha256"):
        assert field in recipe
    assert "linux/amd64" in recipe
    assert "git clone" not in recipe and "bootstrap.sh" not in recipe


def test_mode_checks_precede_offline_install():
    # A private umask on a copied context preserves hashes but can block UID 65532.
    before = RECIPE.read_text().split("-m pip install", 1)[0]
    assert "find package -type d ! -perm 0755" in before
    assert "find package -type f" in before and "! -perm 0644" in before
    assert "package/libexec/dock" in before and "package/bin/ud2" in before
    assert "%a" in before


def test_runtime_image_carries_the_license_texts():
    # The context holds 21 host files, LICENSE, NOTICE, THIRD_PARTY_NOTICES, the
    # two programs and manifest.json under package/, four wheels, the lock and
    # SHA256SUMS. The runtime stage copies package/ whole to /opt/udr/.
    from scripts import container_context, stage

    recipe = RECIPE.read_text()
    build, runtime = recipe.split("FROM base AS runtime")
    package = container_context.HOST | container_context.PROGRAMS | {"manifest.json"}
    count = len(package) + len(container_context.RUNTIME) + 2
    assert re.search(r'find \. -mindepth 1 ! -type d \| wc -l\)" = (\d+);', build)[1] == str(count) == "32"
    assert set(stage.RIGHTS) <= container_context.HOST
    for name in stage.RIGHTS:
        assert f"package/$name" in build and name in build
    assert "COPY --from=install /input/package/ /opt/udr/" in runtime


def test_notices_cover_linked_standard_library_sources():
    """Four observed functions live behind cross-directory source links."""
    notice = (ROOT / "THIRD_PARTY_NOTICES").read_text()
    for path in (
        "core-math/COPYRIGHT", "core-math/LICENSE", "go/LICENSE", "mimalloc/LICENSE",
        "core-math/core/src/num/elementary/arc.rt", "go/alloc/src/vec/copying.rt",
        "go/core/src/str/print_float.rt", "mimalloc/heap/src/local.rt",
    ):
        assert f"Source: rattle/library/third_party/{path}\n" in notice
