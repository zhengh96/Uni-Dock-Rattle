import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def upstream():
    default = Path(__file__).resolve().parents[2] / "upstream"
    return Path(os.environ.get("ORIGINAL", default)).resolve(strict=True)


@pytest.fixture(scope="session")
def tyk2(upstream):
    return upstream / "unidock/unidock_engine/test/data/ff_minimize/tyk2"


def _packaging():
    from bench import firstcold_profile_release as release
    from bench.profile_export03 import pin
    from bench.run import digest
    from scripts import stage

    host = pin({k: digest(stage.ROOT / k) for k in stage._host_files()})
    return host, release


def _approved():
    host, release = _packaging()
    if host == release.RELEASE_HOST:
        pytest.skip(f"host files digest to RELEASE_HOST {release.RELEASE_HOST}, the 0.1.0 package "
                    f"with thorough. FIRSTCOLD01 requires HOST {release.HOST}. Native and proof "
                    "bytes are checked by tests/test_release_identity.py")
    return host


@pytest.fixture
def approved_package():
    """Run on FIRSTCOLD01 and report both digests on the reviewed 0.1.0 package."""
    return _approved()


@pytest.fixture(scope="module")
def approved_package_module():
    return _approved()


@pytest.fixture
def approved_drivers():
    """Run only with the FIRSTCOLD profile drivers; skip with both digests on the 0.1.0 corpus reader."""
    from bench import profile_export03 as profile
    from bench.run import digest

    drivers = {"bench/" + name: digest(profile.ROOT / "bench" / name) for name in profile.FILES}
    if profile.pin(drivers) == profile.RELEASE_DRIVER:
        pytest.skip(f"profile drivers digest to RELEASE_DRIVER {profile.RELEASE_DRIVER}, where "
                    f"bench/corpus.py has no built-in download address, not the FIRSTCOLD profile "
                    f"DRIVER {profile.DRIVER}")
