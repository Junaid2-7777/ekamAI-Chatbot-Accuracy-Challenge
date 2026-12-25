import httpx
import pytest

from evaluation.postgres import cluster
from evaluation.practice import load, pack_path


@pytest.fixture(scope="session")
def pg():
    with cluster() as instance:
        yield instance


@pytest.fixture(scope="session")
def practice(pg):
    if not pack_path():
        pytest.skip("Private practice ZIP is not installed")
    db = pg.database()
    return db, load(db)


# Each business family gets a fresh service. Production admission stays bounded even
# as the suite grows beyond one process's maximum number of registrations.
@pytest.fixture(scope="module")
def live(pg):
    from evaluation.http import server

    with server(pg.port) as app:
        yield app
        assert not app.log.read_bytes(), "Runtime emitted output"


@pytest.fixture(scope="module")
def client(live):
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=60) as c:
        yield c
